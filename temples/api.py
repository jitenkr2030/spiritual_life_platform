import uuid
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from core.permissions import IsRoleOrReadOnly, is_admin_user
from core.services import notify_user
from temples.models import DarshanBookingRequest, Temple, TempleEvent, TemplePartner, TempleSchedule


class TempleScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = TempleSchedule
        fields = "__all__"


class TempleEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = TempleEvent
        fields = "__all__"


class TemplePartnerSerializer(serializers.ModelSerializer):
    class Meta:
        model = TemplePartner
        fields = "__all__"


class TempleSerializer(serializers.ModelSerializer):
    schedules = TempleScheduleSerializer(many=True, read_only=True)
    events = TempleEventSerializer(many=True, read_only=True)

    class Meta:
        model = Temple
        fields = "__all__"


class DarshanBookingRequestSerializer(serializers.ModelSerializer):
    temple_name = serializers.CharField(source="temple.name", read_only=True)
    disclaimer = serializers.SerializerMethodField()

    class Meta:
        model = DarshanBookingRequest
        fields = "__all__"
        read_only_fields = ["user", "reference_code", "status"]

    def get_disclaimer(self, obj):
        return "Planned darshan assistance request; entry is subject to official temple trust rules and queue conditions."


class TempleViewSet(viewsets.ModelViewSet):
    queryset = Temple.objects.filter(verified=True).prefetch_related("schedules", "events")
    serializer_class = TempleSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("temple_manager", "admin")
    search_fields = ["name", "city", "state", "deity", "description"]
    filterset_fields = ["city", "state", "deity", "verified"]

    @action(detail=True, methods=["get"])
    def live_darshan(self, request, pk=None):
        temple = self.get_object()
        return Response(
            {
                "temple": temple.name,
                "live_stream_url": temple.live_stream_url,
                "virtual_tour_url": temple.virtual_tour_url,
                "queue_status": temple.queue_status,
                "official_booking_url": temple.official_booking_url,
            }
        )

    @action(detail=True, methods=["patch"], permission_classes=[permissions.IsAuthenticated])
    def partner_update(self, request, pk=None):
        temple = self.get_object()
        partner = getattr(temple, "partner", None)
        if not (is_admin_user(request.user) or (partner and partner.user == request.user)):
            return Response({"detail": "Only the verified temple partner can update this temple."}, status=status.HTTP_403_FORBIDDEN)
        for field in ("opening_hours", "queue_status", "darshan_info", "vip_darshan_info", "live_stream_url", "visitor_guidelines"):
            if field in request.data:
                setattr(temple, field, request.data[field])
        temple.save()
        return Response(TempleSerializer(temple).data)


class TempleScheduleViewSet(viewsets.ModelViewSet):
    queryset = TempleSchedule.objects.all()
    serializer_class = TempleScheduleSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("temple_manager", "admin")
    filterset_fields = ["temple", "schedule_type"]


class TempleEventViewSet(viewsets.ModelViewSet):
    queryset = TempleEvent.objects.all()
    serializer_class = TempleEventSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("temple_manager", "admin")
    filterset_fields = ["temple", "event_type"]


class TemplePartnerViewSet(viewsets.ModelViewSet):
    queryset = TemplePartner.objects.all()
    serializer_class = TemplePartnerSerializer
    permission_classes = [permissions.IsAuthenticated]


class DarshanBookingRequestViewSet(viewsets.ModelViewSet):
    serializer_class = DarshanBookingRequestSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return DarshanBookingRequest.objects.all()
        return DarshanBookingRequest.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        ref = "DRS" + uuid.uuid4().hex[:8].upper()
        req = serializer.save(user=self.request.user, reference_code=ref)
        notify_user(
            self.request.user,
            f"Darshan Request Logged: {ref}",
            f"Your {req.service_type} request for {req.temple.name} on {req.preferred_date} has been received.",
        )
