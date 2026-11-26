from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import Count, Sum
from rest_framework import permissions, serializers, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from core.models import AuditLog, Notification, PlatformSetting, SupportTicket
from core.permissions import IsAdminRole, is_admin_user
from core.services import mark_notification_read
from events.models import Event, EventTicket
from finance.models import Payment
from marketplace.models import Donation, Order
from music.models import Track
from temples.models import Temple
from tourism.models import Booking, Departure, Destination, TourOperator, TourPackage

# Backward-compatible re-exports
from tourism.api import (  # noqa: F401
    BookingViewSet,
    DepartureViewSet,
    DestinationViewSet,
    TourPackageViewSet as PackageViewSet,
)
from temples.api import TempleViewSet  # noqa: F401
from music.api import ArtistViewSet, TrackViewSet  # noqa: F401
from events.api import EventViewSet  # noqa: F401
from marketplace.api import ProductViewSet  # noqa: F401

User = get_user_model()


class PlatformSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformSetting
        fields = "__all__"


class SupportTicketSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = SupportTicket
        fields = "__all__"
        read_only_fields = ["user"]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = "__all__"
        read_only_fields = ["user"]


class AuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source="actor.username", read_only=True)

    class Meta:
        model = AuditLog
        fields = "__all__"


class PlatformSettingViewSet(viewsets.ModelViewSet):
    queryset = PlatformSetting.objects.all()
    serializer_class = PlatformSettingSerializer
    permission_classes = [IsAdminRole]


class SupportTicketViewSet(viewsets.ModelViewSet):
    serializer_class = SupportTicketSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["category", "status", "priority"]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return SupportTicket.objects.all()
        return SupportTicket.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def resolve(self, request, pk=None):
        ticket = self.get_object()
        ticket.status = "resolved"
        ticket.resolution_notes = request.data.get("resolution_notes", "Resolved")
        ticket.save(update_fields=["status", "resolution_notes", "updated_at"])
        return Response(SupportTicketSerializer(ticket).data)


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        notif = self.get_object()
        mark_notification_read(notif)
        return Response(NotificationSerializer(notif).data)

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        for notif in Notification.objects.filter(user=request.user, read_at__isnull=True):
            mark_notification_read(notif)
        return Response({"status": "all_read"})


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminRole]


@api_view(["GET"])
@permission_classes([IsAdminRole])
def admin_bi_analytics(request):
    total_users = User.objects.count()
    active_users = User.objects.filter(is_active=True).count()
    bookings = Booking.objects.all()
    confirmed_bookings = bookings.filter(status__in=["confirmed", "completed"])
    tour_revenue = confirmed_bookings.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    paid_tickets = EventTicket.objects.filter(status__in=["paid", "checked_in"])
    event_revenue = paid_tickets.aggregate(s=Sum("total_amount"))["s"] or Decimal("0")
    marketplace_revenue = Order.objects.filter(status__in=["paid", "shipped", "delivered"]).aggregate(s=Sum("total"))["s"] or Decimal("0")
    donations_total = Donation.objects.aggregate(s=Sum("amount"))["s"] or Decimal("0")

    total_b_count = bookings.count()
    cancelled_count = bookings.filter(status="cancelled").count()
    repeat_users = bookings.values("user").annotate(c=Count("id")).filter(c__gt=1).count()
    unique_bookers = bookings.values("user").distinct().count()

    revenue_by_operator = [
        {
            "operator": op.name,
            "revenue": str(
                Booking.objects.filter(departure__package__operator=op, status__in=["confirmed", "completed"]).aggregate(
                    s=Sum("amount")
                )["s"]
                or Decimal("0")
            ),
        }
        for op in TourOperator.objects.all()[:10]
    ]
    popular_temples = list(Temple.objects.values("id", "name", "city").annotate(requests=Count("darshan_requests")).order_by("-requests")[:5])
    popular_tracks = list(Track.objects.values("id", "title", "play_count").order_by("-play_count")[:5])
    popular_events = list(Event.objects.values("id", "title").annotate(tickets_cnt=Count("tickets")).order_by("-tickets_cnt")[:5])

    return Response(
        {
            "users": {"total": total_users, "active": active_users},
            "tourism": {
                "packages": TourPackage.objects.count(),
                "departures": Departure.objects.count(),
                "total_bookings": total_b_count,
                "confirmed_bookings": confirmed_bookings.count(),
                "cancellation_rate_percent": round((cancelled_count / total_b_count * 100), 2) if total_b_count else 0,
                "repeat_booking_rate_percent": round((repeat_users / unique_bookers * 100), 2) if unique_bookers else 0,
                "average_booking_value": str((tour_revenue / confirmed_bookings.count()).quantize(Decimal("0.01"))) if confirmed_bookings.exists() else "0.00",
                "tour_revenue": str(tour_revenue),
            },
            "events": {"tickets_sold": paid_tickets.count(), "event_revenue": str(event_revenue)},
            "marketplace": {"marketplace_revenue": str(marketplace_revenue), "donations_total": str(donations_total)},
            "payments_settled": str(Payment.objects.filter(status="success").aggregate(s=Sum("amount"))["s"] or Decimal("0")),
            "revenue_by_operator": revenue_by_operator,
            "popular_temples": popular_temples,
            "popular_tracks": popular_tracks,
            "popular_events": popular_events,
            "destinations_count": Destination.objects.count(),
        }
    )
