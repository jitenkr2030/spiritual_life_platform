from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from core.permissions import HasRolePermission, is_admin_user
from core.services import notify_user
from operations.models import BoardingRecord, GPSLog, HotelCheckIn, TripAssignment, TripExpense, TripIncident
from tourism.models import Booking, Departure


class TripAssignmentSerializer(serializers.ModelSerializer):
    package_title = serializers.CharField(source="departure.package.title", read_only=True)
    driver_name = serializers.CharField(source="driver.username", read_only=True)
    tour_manager_name = serializers.CharField(source="tour_manager.username", read_only=True)

    class Meta:
        model = TripAssignment
        fields = "__all__"


class BoardingRecordSerializer(serializers.ModelSerializer):
    booking_reference = serializers.CharField(source="booking.booking_reference", read_only=True)

    class Meta:
        model = BoardingRecord
        fields = "__all__"


class GPSLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = GPSLog
        fields = "__all__"


class TripIncidentSerializer(serializers.ModelSerializer):
    class Meta:
        model = TripIncident
        fields = "__all__"
        read_only_fields = ["reported_by"]


class TripExpenseSerializer(serializers.ModelSerializer):
    class Meta:
        model = TripExpense
        fields = "__all__"
        read_only_fields = ["submitted_by", "status"]


class HotelCheckInSerializer(serializers.ModelSerializer):
    class Meta:
        model = HotelCheckIn
        fields = "__all__"


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def operations_dashboard(request):
    if not (is_admin_user(request.user) or getattr(getattr(request.user, "profile", None), "role", "") in ("operator", "driver", "tour_manager")):
        return Response({"detail": "Operations role required."}, status=status.HTTP_403_FORBIDDEN)
    today = timezone.localdate()
    departures = Departure.objects.select_related("package").all()
    today_deps = departures.filter(departure_at__date=today)
    confirmed_pax = Booking.objects.filter(status="confirmed").aggregate(total=Sum("passenger_count"))["total"] or 0
    return Response(
        {
            "todays_departures": today_deps.count(),
            "scheduled_departures": departures.filter(status="scheduled").count(),
            "confirmed_passengers": confirmed_pax,
            "available_seats_total": departures.filter(status="scheduled").aggregate(s=Sum("available_seats"))["s"] or 0,
            "pending_bookings": Booking.objects.filter(status="pending").count(),
            "cancelled_bookings": Booking.objects.filter(status="cancelled").count(),
            "open_incidents": TripIncident.objects.filter(resolved=False).count(),
            "pending_expenses": TripExpense.objects.filter(status="submitted").count(),
        }
    )


class TripAssignmentViewSet(viewsets.ModelViewSet):
    serializer_class = TripAssignmentSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = ("operator", "driver", "tour_manager", "admin")

    def get_queryset(self):
        user = self.request.user
        if is_admin_user(user):
            return TripAssignment.objects.select_related("departure__package", "vehicle", "driver", "tour_manager").all()
        return TripAssignment.objects.select_related("departure__package", "vehicle", "driver", "tour_manager").filter(
            Q(driver=user) | Q(tour_manager=user) | Q(departure__package__operator__owner=user)
        )

    @action(detail=True, methods=["get"])
    def manifest(self, request, pk=None):
        assignment = self.get_object()
        bookings = Booking.objects.filter(departure=assignment.departure).exclude(status="cancelled")
        records = BoardingRecord.objects.filter(booking__in=bookings)
        return Response(
            {
                "departure": str(assignment.departure),
                "vehicle": assignment.vehicle.registration_number,
                "passengers": BoardingRecordSerializer(records, many=True).data,
            }
        )

    @action(detail=True, methods=["post"])
    def start_trip(self, request, pk=None):
        assignment = self.get_object()
        assignment.status = "in_transit"
        assignment.started_at = timezone.now()
        assignment.save(update_fields=["status", "started_at", "updated_at"])
        assignment.departure.status = "departed"
        assignment.departure.save(update_fields=["status", "updated_at"])
        return Response(TripAssignmentSerializer(assignment).data)

    @action(detail=True, methods=["post"])
    def complete_trip(self, request, pk=None):
        assignment = self.get_object()
        assignment.status = "completed"
        assignment.completed_at = timezone.now()
        assignment.save(update_fields=["status", "completed_at", "updated_at"])
        assignment.departure.status = "completed"
        assignment.departure.save(update_fields=["status", "updated_at"])
        Booking.objects.filter(departure=assignment.departure, status="confirmed").update(status="completed")
        return Response(TripAssignmentSerializer(assignment).data)


class BoardingRecordViewSet(viewsets.ModelViewSet):
    queryset = BoardingRecord.objects.select_related("booking").all()
    serializer_class = BoardingRecordSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = ("operator", "driver", "tour_manager", "admin")

    @action(detail=False, methods=["post"])
    def scan_qr(self, request):
        qr_token = request.data.get("qr_token")
        booking_ref = request.data.get("booking_reference")
        booking = None
        if qr_token:
            booking = Booking.objects.filter(qr_token=qr_token).first()
        elif booking_ref:
            booking = Booking.objects.filter(booking_reference=booking_ref).first()
        if not booking:
            return Response({"detail": "Booking not found."}, status=status.HTTP_404_NOT_FOUND)
        records = BoardingRecord.objects.filter(booking=booking)
        now = timezone.now()
        updated = records.update(checked_in_at=now, checked_in_by=request.user)
        notify_user(booking.user, "Boarding Verified", f"Passengers for {booking.booking_reference} checked in.")
        return Response({"booking_reference": booking.booking_reference, "checked_in_passengers": updated, "checked_in_at": now})


class GPSLogViewSet(viewsets.ModelViewSet):
    queryset = GPSLog.objects.all()
    serializer_class = GPSLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["departure"]

    @action(detail=False, methods=["get"])
    def latest(self, request):
        dep_id = request.query_params.get("departure")
        if not dep_id:
            return Response({"detail": "departure query param required."}, status=status.HTTP_400_BAD_REQUEST)
        log = GPSLog.objects.filter(departure_id=dep_id).first()
        if not log:
            return Response({"detail": "No GPS logs recorded yet."}, status=status.HTTP_404_NOT_FOUND)
        return Response(GPSLogSerializer(log).data)


class TripIncidentViewSet(viewsets.ModelViewSet):
    queryset = TripIncident.objects.all()
    serializer_class = TripIncidentSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = ("operator", "driver", "tour_manager", "admin")

    def perform_create(self, serializer):
        serializer.save(reported_by=self.request.user)

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        incident = self.get_object()
        incident.resolved = True
        incident.resolution_notes = request.data.get("resolution_notes", "Resolved by operations")
        incident.save(update_fields=["resolved", "resolution_notes", "updated_at"])
        return Response(TripIncidentSerializer(incident).data)


class TripExpenseViewSet(viewsets.ModelViewSet):
    queryset = TripExpense.objects.all()
    serializer_class = TripExpenseSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = ("operator", "driver", "tour_manager", "admin")

    def perform_create(self, serializer):
        serializer.save(submitted_by=self.request.user)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        exp = self.get_object()
        exp.status = request.data.get("status", "approved")
        exp.save(update_fields=["status", "updated_at"])
        return Response(TripExpenseSerializer(exp).data)


class HotelCheckInViewSet(viewsets.ModelViewSet):
    queryset = HotelCheckIn.objects.all()
    serializer_class = HotelCheckInSerializer
    permission_classes = [HasRolePermission]
    allowed_roles = ("operator", "driver", "tour_manager", "admin")
