import uuid
from decimal import Decimal
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from accounts.services import award_loyalty_points
from core.permissions import IsRoleOrReadOnly, is_admin_user
from core.services import notify_user
from events.models import Event, EventReview, EventTicket, Sponsorship, TicketType, Venue
from finance.services import validate_and_apply_coupon


class VenueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = "__all__"


class TicketTypeSerializer(serializers.ModelSerializer):
    remaining = serializers.IntegerField(read_only=True)

    class Meta:
        model = TicketType
        fields = "__all__"


class SponsorshipSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sponsorship
        fields = "__all__"


class EventReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventReview
        fields = "__all__"
        read_only_fields = ["user"]


class EventSerializer(serializers.ModelSerializer):
    venue_name = serializers.CharField(source="venue.name", read_only=True)
    venue_city = serializers.CharField(source="venue.city", read_only=True)
    ticket_types = TicketTypeSerializer(many=True, read_only=True)

    class Meta:
        model = Event
        fields = "__all__"
        read_only_fields = ["organizer"]


class EventTicketSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source="event.title", read_only=True)
    ticket_type_name = serializers.CharField(source="ticket_type.name", read_only=True)

    class Meta:
        model = EventTicket
        fields = "__all__"
        read_only_fields = ["buyer", "ticket_code", "qr_token", "total_amount", "discount_amount", "status", "checked_in_at", "checked_in_by"]


class VenueViewSet(viewsets.ModelViewSet):
    queryset = Venue.objects.all()
    serializer_class = VenueSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("organizer", "admin")
    search_fields = ["name", "city"]
    filterset_fields = ["city", "verified"]


class EventViewSet(viewsets.ModelViewSet):
    queryset = Event.objects.filter(published=True).select_related("venue", "organizer").prefetch_related("ticket_types")
    serializer_class = EventSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("organizer", "admin")
    search_fields = ["title", "category", "description", "venue__city", "venue__name"]
    filterset_fields = ["category", "featured", "venue__city"]
    ordering_fields = ["starts_at", "created_at"]

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user)

    @action(detail=True, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def attendees(self, request, pk=None):
        event = self.get_object()
        if event.organizer != request.user and not is_admin_user(request.user):
            return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        tickets = EventTicket.objects.filter(event=event).select_related("buyer", "ticket_type")
        data = [
            {
                "ticket_code": t.ticket_code,
                "buyer": t.buyer.username,
                "ticket_type": t.ticket_type.name,
                "quantity": t.quantity,
                "total_amount": str(t.total_amount),
                "status": t.status,
                "checked_in_at": t.checked_in_at,
            }
            for t in tickets
        ]
        return Response({"event": event.title, "total_tickets": len(data), "attendees": data})

    @action(detail=True, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def revenue(self, request, pk=None):
        event = self.get_object()
        if event.organizer != request.user and not is_admin_user(request.user):
            return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        paid = EventTicket.objects.filter(event=event, status__in=["paid", "checked_in"])
        ticket_rev = sum((t.total_amount for t in paid), Decimal("0"))
        sponsor_rev = sum((s.amount for s in event.sponsorships.all()), Decimal("0"))
        return Response(
            {
                "event": event.title,
                "tickets_sold": sum(t.quantity for t in paid),
                "ticket_revenue": str(ticket_rev),
                "sponsorship_revenue": str(sponsor_rev),
                "total_revenue": str(ticket_rev + sponsor_rev),
            }
        )


class TicketTypeViewSet(viewsets.ModelViewSet):
    queryset = TicketType.objects.all()
    serializer_class = TicketTypeSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("organizer", "admin")
    filterset_fields = ["event", "tier"]


class EventTicketViewSet(viewsets.ModelViewSet):
    serializer_class = EventTicketSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return EventTicket.objects.select_related("event", "ticket_type").all()
        return EventTicket.objects.select_related("event", "ticket_type").filter(buyer=self.request.user)

    def create(self, request, *args, **kwargs):
        tt_id = request.data.get("ticket_type")
        quantity = int(request.data.get("quantity", 1))
        coupon_code = (request.data.get("coupon_code") or "").strip()
        if quantity < 1:
            return Response({"detail": "Quantity must be at least 1."}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            tt = TicketType.objects.select_for_update().select_related("event").get(pk=tt_id)
            if tt.sold + quantity > tt.capacity:
                return Response({"detail": "Not enough tickets remaining."}, status=status.HTTP_409_CONFLICT)
            subtotal = tt.price * quantity
            discount = Decimal("0")
            if coupon_code:
                try:
                    discount, _ = validate_and_apply_coupon(coupon_code, subtotal, vertical="events", consume=True)
                except ValueError as exc:
                    return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

            tt.sold = F("sold") + quantity
            tt.save(update_fields=["sold", "updated_at"])
            total = max(Decimal("0"), subtotal - discount)
            code = "EVT-" + uuid.uuid4().hex[:8].upper()
            ticket = EventTicket.objects.create(
                event=tt.event,
                ticket_type=tt,
                buyer=request.user,
                ticket_code=code,
                qr_token=uuid.uuid4(),
                quantity=quantity,
                selected_seats=request.data.get("selected_seats", []),
                coupon_code=coupon_code,
                discount_amount=discount,
                total_amount=total,
                status="paid",
            )
            award_loyalty_points(request.user, max(5, int(total // 100)), f"Event ticket {code}", code)
            notify_user(
                request.user,
                f"Event Ticket Confirmed: {code}",
                f"{quantity}x {tt.name} for {tt.event.title}. QR Code: {ticket.qr_token}",
            )
        return Response(EventTicketSerializer(ticket).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def check_in(self, request):
        code = request.data.get("ticket_code")
        qr_token = request.data.get("qr_token")
        ticket = None
        if code:
            ticket = EventTicket.objects.select_related("event").filter(ticket_code=code).first()
        elif qr_token:
            ticket = EventTicket.objects.select_related("event").filter(qr_token=qr_token).first()
        if not ticket:
            return Response({"detail": "Ticket not found."}, status=status.HTTP_404_NOT_FOUND)
        if ticket.event.organizer != request.user and not is_admin_user(request.user):
            return Response({"detail": "Only organizer or admin can scan tickets."}, status=status.HTTP_403_FORBIDDEN)
        if ticket.status == "checked_in":
            return Response({"detail": "Ticket already checked in.", "checked_in_at": ticket.checked_in_at}, status=status.HTTP_400_BAD_REQUEST)
        if ticket.status in ("cancelled", "refunded"):
            return Response({"detail": f"Cannot check in {ticket.status} ticket."}, status=status.HTTP_400_BAD_REQUEST)
        ticket.status = "checked_in"
        ticket.checked_in_at = timezone.now()
        ticket.checked_in_by = request.user
        ticket.save(update_fields=["status", "checked_in_at", "checked_in_by", "updated_at"])
        return Response({"status": "checked_in", "ticket_code": ticket.ticket_code, "checked_in_at": ticket.checked_in_at})

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        ticket = self.get_object()
        if ticket.status in ("cancelled", "refunded", "checked_in"):
            return Response({"detail": f"Cannot cancel a {ticket.status} ticket."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            TicketType.objects.filter(pk=ticket.ticket_type_id).update(sold=F("sold") - ticket.quantity)
            ticket.status = "cancelled"
            ticket.save(update_fields=["status", "updated_at"])
        return Response(EventTicketSerializer(ticket).data)


class SponsorshipViewSet(viewsets.ModelViewSet):
    queryset = Sponsorship.objects.all()
    serializer_class = SponsorshipSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("organizer", "admin")
    filterset_fields = ["event"]


class EventReviewViewSet(viewsets.ModelViewSet):
    queryset = EventReview.objects.all()
    serializer_class = EventReviewSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filterset_fields = ["event"]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
