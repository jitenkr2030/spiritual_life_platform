import uuid
from decimal import Decimal
from django.db import transaction
from django.db.models import F
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from accounts.services import award_loyalty_points
from core.permissions import IsRoleOrReadOnly, is_admin_user
from core.services import notify_user
from finance.services import validate_and_apply_coupon
from marketplace.models import (
    CartItem,
    Donation,
    DonationCampaign,
    Order,
    OrderItem,
    Product,
    ProductReview,
    Seller,
    WishlistItem,
)


class SellerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seller
        fields = "__all__"
        read_only_fields = ["user", "verified"]


class ProductReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductReview
        fields = "__all__"
        read_only_fields = ["user"]


class ProductSerializer(serializers.ModelSerializer):
    seller_name = serializers.CharField(source="seller.store_name", read_only=True)

    class Meta:
        model = Product
        fields = "__all__"


class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    unit_price = serializers.DecimalField(source="product.price", max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = CartItem
        fields = "__all__"
        read_only_fields = ["user"]


class WishlistItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = WishlistItem
        fields = "__all__"
        read_only_fields = ["user"]


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = OrderItem
        fields = "__all__"


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = "__all__"
        read_only_fields = ["user", "order_number", "total", "discount_amount", "status"]


class DonationCampaignSerializer(serializers.ModelSerializer):
    class Meta:
        model = DonationCampaign
        fields = "__all__"


class DonationSerializer(serializers.ModelSerializer):
    campaign_title = serializers.CharField(source="campaign.title", read_only=True)

    class Meta:
        model = Donation
        fields = "__all__"
        read_only_fields = ["donor", "receipt_number", "status"]


class SellerViewSet(viewsets.ModelViewSet):
    queryset = Seller.objects.all()
    serializer_class = SellerSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("seller", "admin")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.filter(active=True).select_related("seller")
    serializer_class = ProductSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("seller", "admin")
    search_fields = ["name", "category", "description", "festival_tag"]
    filterset_fields = ["category", "is_prasad", "temple", "festival_tag"]
    ordering_fields = ["price", "created_at"]

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def review(self, request, pk=None):
        product = self.get_object()
        review, _ = ProductReview.objects.update_or_create(
            product=product,
            user=request.user,
            defaults={"rating": request.data.get("rating", 5), "comments": request.data.get("comments", "")},
        )
        return Response(ProductReviewSerializer(review).data)


class CartViewSet(viewsets.ModelViewSet):
    serializer_class = CartItemSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return CartItem.objects.filter(user=self.request.user).select_related("product")

    def create(self, request, *args, **kwargs):
        product_id = request.data.get("product")
        qty = int(request.data.get("quantity", 1))
        product = Product.objects.filter(pk=product_id, active=True).first()
        if not product:
            return Response({"detail": "Product not found."}, status=status.HTTP_404_NOT_FOUND)
        item, created = CartItem.objects.get_or_create(user=request.user, product=product, defaults={"quantity": qty})
        if not created:
            item.quantity += qty
            item.save(update_fields=["quantity", "updated_at"])
        return Response(CartItemSerializer(item).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def checkout(self, request):
        address = (request.data.get("shipping_address") or "").strip()
        if not address:
            return Response({"detail": "shipping_address is required."}, status=status.HTTP_400_BAD_REQUEST)
        coupon_code = (request.data.get("coupon_code") or "").strip()

        with transaction.atomic():
            cart_items = list(CartItem.objects.select_for_update().filter(user=request.user).select_related("product"))
            if not cart_items:
                return Response({"detail": "Cart is empty."}, status=status.HTTP_400_BAD_REQUEST)

            subtotal = Decimal("0")
            for ci in cart_items:
                prod = Product.objects.select_for_update().get(pk=ci.product_id)
                if prod.stock < ci.quantity:
                    return Response({"detail": f"Insufficient stock for {prod.name}."}, status=status.HTTP_409_CONFLICT)
                unit = prod.price * (Decimal("1") - (prod.discount_percent / Decimal("100")))
                subtotal += unit * ci.quantity

            discount = Decimal("0")
            if coupon_code:
                try:
                    discount, _ = validate_and_apply_coupon(coupon_code, subtotal, vertical="marketplace", consume=True)
                except ValueError as exc:
                    return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

            total = max(Decimal("0"), subtotal - discount)
            order_num = "ORD-" + uuid.uuid4().hex[:8].upper()
            order = Order.objects.create(
                user=request.user,
                order_number=order_num,
                status="paid",
                coupon_code=coupon_code,
                discount_amount=discount,
                total=total,
                shipping_address=address,
            )
            for ci in cart_items:
                Product.objects.filter(pk=ci.product_id).update(stock=F("stock") - ci.quantity)
                unit = ci.product.price * (Decimal("1") - (ci.product.discount_percent / Decimal("100")))
                OrderItem.objects.create(order=order, product=ci.product, quantity=ci.quantity, unit_price=unit)

            CartItem.objects.filter(user=request.user).delete()
            award_loyalty_points(request.user, max(5, int(total // 100)), f"Marketplace order {order_num}", order_num)
            notify_user(request.user, f"Order Confirmed: {order_num}", f"Order total ₹{total} will ship to {address}.")
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class WishlistViewSet(viewsets.ModelViewSet):
    serializer_class = WishlistItemSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return WishlistItem.objects.filter(user=self.request.user).select_related("product")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return Order.objects.prefetch_related("items__product").all()
        return Order.objects.prefetch_related("items__product").filter(user=self.request.user)

    @action(detail=True, methods=["post"])
    def request_return(self, request, pk=None):
        order = self.get_object()
        order.return_requested = True
        order.return_reason = request.data.get("reason", "Customer requested return")
        order.status = "returned"
        order.save(update_fields=["return_requested", "return_reason", "status", "updated_at"])
        return Response(OrderSerializer(order).data)


class DonationCampaignViewSet(viewsets.ModelViewSet):
    queryset = DonationCampaign.objects.filter(active=True)
    serializer_class = DonationCampaignSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("temple_manager", "admin")
    filterset_fields = ["category", "verified"]
    search_fields = ["title", "organization"]


class DonationViewSet(viewsets.ModelViewSet):
    serializer_class = DonationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return Donation.objects.select_related("campaign").all()
        return Donation.objects.select_related("campaign").filter(donor=self.request.user)

    def create(self, request, *args, **kwargs):
        campaign_id = request.data.get("campaign")
        amount = Decimal(str(request.data.get("amount", 0)))
        if amount <= 0:
            return Response({"detail": "Donation amount must be positive."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            campaign = DonationCampaign.objects.select_for_update().get(pk=campaign_id)
            receipt = "DON-" + uuid.uuid4().hex[:8].upper()
            donation = Donation.objects.create(
                campaign=campaign,
                donor=request.user,
                amount=amount,
                is_recurring=bool(request.data.get("is_recurring", False)),
                frequency=request.data.get("frequency", "one_time"),
                receipt_number=receipt,
            )
            DonationCampaign.objects.filter(pk=campaign.pk).update(raised_amount=F("raised_amount") + amount)
            notify_user(
                request.user,
                f"Donation Receipt: {receipt}",
                f"Thank you for contributing ₹{amount} to {campaign.title} ({campaign.organization}).",
            )
        return Response(DonationSerializer(donation).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def receipt(self, request, pk=None):
        d = self.get_object()
        return Response(
            {
                "receipt_number": d.receipt_number,
                "donor": d.donor.username,
                "campaign": d.campaign.title,
                "organization": d.campaign.organization,
                "amount": str(d.amount),
                "tax_80g_eligible": d.tax_80g_eligible,
                "donated_at": d.created_at,
            }
        )
