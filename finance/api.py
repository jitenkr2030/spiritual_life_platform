import uuid
from decimal import Decimal
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from core.permissions import IsAdminRole, is_admin_user
from core.services import log_audit, notify_user
from finance.models import CommissionRule, Coupon, Payment, Payout, Refund
from finance.services import create_payment_order, validate_and_apply_coupon, verify_payment_signature
from tourism.models import Booking, TourOperator


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = "__all__"
        read_only_fields = ["user", "provider_order_id", "status"]


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = "__all__"
        read_only_fields = ["status", "processed_at"]


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = "__all__"


class CommissionRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommissionRule
        fields = "__all__"


class PayoutSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payout
        fields = "__all__"


class PaymentViewSet(viewsets.ModelViewSet):
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return Payment.objects.all()
        return Payment.objects.filter(user=self.request.user)

    @action(detail=False, methods=["post"])
    def create_order(self, request):
        purpose = request.data.get("purpose", "tour_booking")
        reference = request.data.get("reference") or ("PAY-" + uuid.uuid4().hex[:10].upper())
        amount = Decimal(str(request.data.get("amount", 0)))
        if amount <= 0:
            return Response({"detail": "Amount must be positive."}, status=status.HTTP_400_BAD_REQUEST)
        payment = create_payment_order(request.user, purpose, amount, reference, request.data.get("metadata"))
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        payment = self.get_object()
        provider_payment_id = request.data.get("provider_payment_id", "")
        signature = request.data.get("provider_signature", "")
        if not verify_payment_signature(payment, provider_payment_id, signature):
            payment.status = "failed"
            payment.save(update_fields=["status", "updated_at"])
            return Response({"detail": "Payment verification failed."}, status=status.HTTP_400_BAD_REQUEST)
        payment.provider_payment_id = provider_payment_id
        payment.provider_signature = signature
        payment.status = "success"
        payment.save(update_fields=["provider_payment_id", "provider_signature", "status", "updated_at"])

        # Mark linked tour booking confirmed if reference matches
        booking = Booking.objects.filter(booking_reference=payment.reference).first()
        if booking:
            booking.advance_paid = booking.advance_paid + payment.amount
            if booking.advance_paid >= booking.amount:
                booking.status = "confirmed"
            booking.save(update_fields=["advance_paid", "status", "updated_at"])

        notify_user(payment.user, "Payment Successful", f"Payment {payment.reference} of ₹{payment.amount} succeeded.")
        log_audit(request.user, "payment_verified", "Payment", payment.id, {"reference": payment.reference}, request)
        return Response(PaymentSerializer(payment).data)


class RefundViewSet(viewsets.ModelViewSet):
    serializer_class = RefundSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return Refund.objects.all()
        return Refund.objects.filter(payment__user=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def process(self, request, pk=None):
        refund = self.get_object()
        refund.status = "processed"
        refund.processed_at = timezone.now()
        refund.save(update_fields=["status", "processed_at", "updated_at"])
        refund.payment.status = "refunded"
        refund.payment.save(update_fields=["status", "updated_at"])
        Booking.objects.filter(booking_reference=refund.payment.reference).update(status="refunded")
        notify_user(refund.payment.user, "Refund Processed", f"Refund of ₹{refund.amount} for {refund.payment.reference} completed.")
        return Response(RefundSerializer(refund).data)


class CouponViewSet(viewsets.ModelViewSet):
    queryset = Coupon.objects.all()
    serializer_class = CouponSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "validate_code"):
            return [permissions.IsAuthenticatedOrReadOnly()]
        return [IsAdminRole()]

    @action(detail=False, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def validate_code(self, request):
        code = request.data.get("code", "")
        subtotal = Decimal(str(request.data.get("subtotal", 0)))
        vertical = request.data.get("vertical", "all")
        try:
            discount, coupon = validate_and_apply_coupon(code, subtotal, vertical=vertical, consume=False)
        except ValueError as exc:
            return Response({"valid": False, "detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"valid": True, "code": coupon.code, "discount_amount": str(discount)})


class CommissionRuleViewSet(viewsets.ModelViewSet):
    queryset = CommissionRule.objects.all()
    serializer_class = CommissionRuleSerializer
    permission_classes = [IsAdminRole]


class PayoutViewSet(viewsets.ModelViewSet):
    serializer_class = PayoutSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return Payout.objects.all()
        return Payout.objects.filter(payee_user=self.request.user)

    @action(detail=False, methods=["post"], permission_classes=[IsAdminRole])
    def generate_settlements(self, request):
        period = request.data.get("period_label") or timezone.localdate().strftime("%Y-%m")
        created = []
        for op in TourOperator.objects.all():
            confirmed = Booking.objects.filter(departure__package__operator=op, status__in=["confirmed", "completed"])
            gross = sum((b.amount for b in confirmed), Decimal("0"))
            if gross <= 0:
                continue
            comm = (gross * op.commission_percent / Decimal("100")).quantize(Decimal("0.01"))
            net = gross - comm
            ref = f"STL-OP-{op.id}-{period}"
            payout, was_created = Payout.objects.get_or_create(
                reference=ref,
                defaults={
                    "payee_name": op.name,
                    "payee_user": op.owner,
                    "vertical": "tourism",
                    "gross_amount": gross,
                    "commission_amount": comm,
                    "amount": net,
                    "period_label": period,
                    "status": "pending",
                },
            )
            if was_created:
                created.append(PayoutSerializer(payout).data)
        return Response({"generated": len(created), "payouts": created})
