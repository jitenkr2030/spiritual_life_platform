import uuid
from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from accounts.services import award_loyalty_points, get_active_membership_discount_percent, redeem_loyalty_points
from core.permissions import HasRolePermission, IsOwnerOrAdmin, IsRoleOrReadOnly, is_admin_user
from core.services import log_audit, notify_user
from finance.models import Payment, Refund
from finance.services import validate_and_apply_coupon
from operations.models import BoardingRecord
from tourism.models import (
    Booking,
    CustomItinerary,
    Departure,
    Destination,
    Hotel,
    Itinerary,
    PackageStop,
    SeatLock,
    TourOperator,
    TourPackage,
    TravelServiceBooking,
    TravelServiceListing,
    TripReview,
    Vehicle,
)


class DestinationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Destination
        fields = "__all__"


class TourOperatorSerializer(serializers.ModelSerializer):
    class Meta:
        model = TourOperator
        fields = "__all__"
        read_only_fields = ["owner", "verified"]


class PackageStopSerializer(serializers.ModelSerializer):
    destination_name = serializers.CharField(source="destination.name", read_only=True)

    class Meta:
        model = PackageStop
        fields = "__all__"


class ItinerarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Itinerary
        fields = "__all__"


class TourPackageSerializer(serializers.ModelSerializer):
    operator_name = serializers.CharField(source="operator.name", read_only=True)
    stops = PackageStopSerializer(many=True, read_only=True)
    itineraries = ItinerarySerializer(many=True, read_only=True)

    class Meta:
        model = TourPackage
        fields = "__all__"


class DepartureSerializer(serializers.ModelSerializer):
    package_title = serializers.CharField(source="package.title", read_only=True)
    effective_price = serializers.SerializerMethodField()

    class Meta:
        model = Departure
        fields = "__all__"

    def get_effective_price(self, obj):
        return str(obj.price_override if obj.price_override is not None else obj.package.base_price)


class VehicleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vehicle
        fields = "__all__"


class HotelSerializer(serializers.ModelSerializer):
    destination_name = serializers.CharField(source="destination.name", read_only=True)

    class Meta:
        model = Hotel
        fields = "__all__"


class BookingSerializer(serializers.ModelSerializer):
    package_title = serializers.CharField(source="departure.package.title", read_only=True)
    departure_at = serializers.DateTimeField(source="departure.departure_at", read_only=True)
    darshan_disclaimer = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = "__all__"
        read_only_fields = [
            "user",
            "booking_reference",
            "qr_token",
            "invoice_number",
            "discount_amount",
            "amount",
            "status",
            "refund_amount",
        ]

    def get_darshan_disclaimer(self, obj):
        return obj.departure.package.darshan_arrangements


class TripReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = TripReview
        fields = "__all__"


class TravelServiceListingSerializer(serializers.ModelSerializer):
    class Meta:
        model = TravelServiceListing
        fields = "__all__"


class TravelServiceBookingSerializer(serializers.ModelSerializer):
    listing_title = serializers.CharField(source="listing.title", read_only=True)

    class Meta:
        model = TravelServiceBooking
        fields = "__all__"
        read_only_fields = ["user", "booking_reference", "total_amount", "status"]


class CustomItinerarySerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomItinerary
        fields = "__all__"
        read_only_fields = ["user"]


def _active_locked_seats(departure, exclude_user=None):
    now = timezone.now()
    locks = SeatLock.objects.filter(departure=departure, released=False, expires_at__gt=now)
    if exclude_user is not None:
        locks = locks.exclude(user=exclude_user)
    locked = set()
    for lk in locks:
        locked.update(lk.seats or [])
    return locked


def _booked_seats(departure):
    booked = set()
    for b in Booking.objects.filter(departure=departure, status__in=["pending", "confirmed"]):
        booked.update(b.selected_seats or [])
    return booked


class DestinationViewSet(viewsets.ModelViewSet):
    queryset = Destination.objects.all()
    serializer_class = DestinationSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("operator", "admin")
    search_fields = ["name", "state", "country"]
    filterset_fields = ["state", "country", "featured", "is_trending"]
    ordering_fields = ["name", "created_at"]


class TourOperatorViewSet(viewsets.ModelViewSet):
    queryset = TourOperator.objects.all()
    serializer_class = TourOperatorSerializer
    permission_classes = [IsRoleOrReadOnly, IsOwnerOrAdmin]
    allowed_roles = ("operator", "admin")
    search_fields = ["name", "email"]
    filterset_fields = ["verified", "b2b_enabled"]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def analytics(self, request, pk=None):
        operator = self.get_object()
        if not (is_admin_user(request.user) or operator.owner == request.user):
            return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        bookings = Booking.objects.filter(departure__package__operator=operator)
        confirmed = bookings.filter(status__in=["confirmed", "completed"])
        total_revenue = sum((b.amount for b in confirmed), Decimal("0"))
        commission = (total_revenue * operator.commission_percent / Decimal("100")).quantize(Decimal("0.01"))
        return Response(
            {
                "operator": operator.name,
                "packages_count": operator.packages.count(),
                "total_bookings": bookings.count(),
                "confirmed_bookings": confirmed.count(),
                "cancelled_bookings": bookings.filter(status="cancelled").count(),
                "gross_revenue": str(total_revenue),
                "platform_commission": str(commission),
                "net_operator_earnings": str(total_revenue - commission),
            }
        )


class TourPackageViewSet(viewsets.ModelViewSet):
    queryset = TourPackage.objects.filter(active=True).select_related("operator").prefetch_related("stops", "itineraries").order_by("-featured", "id")
    serializer_class = TourPackageSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("operator", "admin")
    search_fields = ["title", "departure_city", "description", "spiritual_interest", "destinations__name", "destinations__state"]
    filterset_fields = [
        "category",
        "departure_city",
        "featured",
        "ladies_only",
        "senior_friendly",
        "family_friendly",
        "is_festival_special",
        "bus_type",
    ]
    ordering_fields = ["base_price", "duration_hours", "created_at"]

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        temple = params.get("temple")
        destination = params.get("destination")
        state = params.get("state")
        min_budget = params.get("min_budget")
        max_budget = params.get("max_budget")
        max_duration = params.get("max_duration")
        travel_date = params.get("travel_date")
        interest = params.get("spiritual_interest")
        if temple:
            qs = qs.filter(Q(title__icontains=temple) | Q(description__icontains=temple) | Q(destinations__name__icontains=temple))
        if destination:
            qs = qs.filter(Q(destinations__name__icontains=destination) | Q(title__icontains=destination))
        if state:
            qs = qs.filter(destinations__state__icontains=state)
        if min_budget:
            qs = qs.filter(base_price__gte=min_budget)
        if max_budget:
            qs = qs.filter(base_price__lte=max_budget)
        if max_duration:
            qs = qs.filter(duration_hours__lte=max_duration)
        if travel_date:
            qs = qs.filter(departures__departure_at__date=travel_date, departures__status="scheduled")
        if interest:
            qs = qs.filter(spiritual_interest__icontains=interest)
        return qs.distinct()

    @action(detail=False, methods=["get"])
    def recommended(self, request):
        qs = self.get_queryset().annotate(dep_count=Count("departures")).order_by("-featured", "-dep_count")[:10]
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=False, methods=["get"])
    def trending(self, request):
        qs = self.get_queryset().annotate(booking_cnt=Count("departures__bookings")).order_by("-booking_cnt")[:10]
        return Response(self.get_serializer(qs, many=True).data)


class DepartureViewSet(viewsets.ModelViewSet):
    queryset = Departure.objects.select_related("package").all()
    serializer_class = DepartureSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("operator", "admin")
    filterset_fields = ["package", "status"]
    ordering_fields = ["departure_at", "available_seats"]

    @action(detail=True, methods=["get"])
    def seat_map(self, request, pk=None):
        departure = self.get_object()
        all_seats = [f"S{i}" for i in range(1, departure.total_seats + 1)]
        booked = _booked_seats(departure)
        locked = _active_locked_seats(departure)
        seat_layout = []
        for s in all_seats:
            state = "available"
            if s in booked:
                state = "booked"
            elif s in locked:
                state = "locked"
            seat_layout.append({"seat": s, "status": state})
        return Response(
            {
                "departure_id": departure.id,
                "total_seats": departure.total_seats,
                "available_seats": departure.available_seats,
                "seats": seat_layout,
            }
        )

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def lock_seats(self, request, pk=None):
        departure = self.get_object()
        seats = request.data.get("seats") or []
        if not isinstance(seats, list) or not seats:
            return Response({"detail": "Provide a non-empty list of seats."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            dep = Departure.objects.select_for_update().get(pk=departure.pk)
            if dep.status != "scheduled":
                return Response({"detail": "Departure is closed for booking."}, status=status.HTTP_400_BAD_REQUEST)
            taken = _booked_seats(dep) | _active_locked_seats(dep, exclude_user=request.user)
            conflicts = [s for s in seats if s in taken]
            if conflicts:
                return Response(
                    {"detail": f"Seats unavailable: {', '.join(conflicts)}"},
                    status=status.HTTP_409_CONFLICT,
                )
            SeatLock.objects.filter(departure=dep, user=request.user, released=False).update(released=True)
            expires = timezone.now() + timedelta(minutes=15)
            lock = SeatLock.objects.create(departure=dep, user=request.user, seats=seats, expires_at=expires)
        return Response({"lock_id": lock.id, "seats": seats, "expires_at": expires}, status=status.HTTP_201_CREATED)


class VehicleViewSet(viewsets.ModelViewSet):
    queryset = Vehicle.objects.all()
    serializer_class = VehicleSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("operator", "admin")
    filterset_fields = ["operator", "verified", "active"]


class HotelViewSet(viewsets.ModelViewSet):
    queryset = Hotel.objects.all()
    serializer_class = HotelSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("operator", "admin")
    search_fields = ["name", "destination__name", "category"]
    filterset_fields = ["destination", "category", "verified"]


class BookingViewSet(viewsets.ModelViewSet):
    serializer_class = BookingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return Booking.objects.select_related("departure__package").all()
        return Booking.objects.select_related("departure__package").filter(user=self.request.user)

    def create(self, request, *args, **kwargs):
        dep_id = request.data.get("departure")
        if not dep_id:
            return Response({"detail": "departure is required."}, status=status.HTTP_400_BAD_REQUEST)

        adult_count = int(request.data.get("adult_count", request.data.get("passenger_count", 1)))
        child_count = int(request.data.get("child_count", 0))
        passenger_count = max(1, adult_count + child_count)
        selected_seats = request.data.get("selected_seats") or []
        coupon_code = (request.data.get("coupon_code") or "").strip()
        loyalty_pts = int(request.data.get("loyalty_points_used", 0) or 0)
        advance_paid = Decimal(str(request.data.get("advance_paid", 0) or 0))
        group_type = request.data.get("group_type", "individual")

        with transaction.atomic():
            departure = Departure.objects.select_for_update().select_related("package").get(pk=dep_id)
            if departure.status != "scheduled":
                return Response({"detail": "Departure is not open for booking."}, status=status.HTTP_400_BAD_REQUEST)
            if departure.booking_closes_at and timezone.now() > departure.booking_closes_at:
                departure.status = "closed"
                departure.save(update_fields=["status", "updated_at"])
                return Response({"detail": "Booking window has closed."}, status=status.HTTP_400_BAD_REQUEST)

            taken = _booked_seats(departure) | _active_locked_seats(departure, exclude_user=request.user)
            if selected_seats and any(s in taken for s in selected_seats):
                return Response({"detail": "One or more selected seats are already reserved."}, status=status.HTTP_409_CONFLICT)

            pkg = departure.package
            adult_price = departure.price_override if departure.price_override is not None else pkg.base_price
            child_price = pkg.child_price if pkg.child_price > 0 else (adult_price * Decimal("0.75"))
            subtotal = (adult_price * adult_count) + (child_price * child_count)

            # Group discount (5+ passengers => 5%, 10+ => 10%)
            discount = Decimal("0")
            if passenger_count >= 10:
                discount += (subtotal * Decimal("0.10")).quantize(Decimal("0.01"))
            elif passenger_count >= 5:
                discount += (subtotal * Decimal("0.05")).quantize(Decimal("0.01"))

            # Membership discount
            mem_pct = get_active_membership_discount_percent(request.user)
            if mem_pct > 0:
                discount += (subtotal * mem_pct / Decimal("100")).quantize(Decimal("0.01"))

            # Coupon discount
            if coupon_code:
                try:
                    c_disc, _ = validate_and_apply_coupon(coupon_code, subtotal, vertical="tourism", consume=True)
                    discount += c_disc
                except ValueError as exc:
                    return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

            # Loyalty redemption (1 point = ₹1)
            if loyalty_pts > 0:
                try:
                    redeem_loyalty_points(request.user, loyalty_pts, "Tour booking discount")
                    discount += Decimal(loyalty_pts)
                except ValueError as exc:
                    return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

            final_amount = max(Decimal("0"), subtotal - discount)
            is_waitlisted = departure.available_seats < passenger_count

            if not is_waitlisted:
                departure.available_seats = F("available_seats") - passenger_count
                departure.save(update_fields=["available_seats", "updated_at"])
                departure.refresh_from_db()
                booking_status = "confirmed" if advance_paid >= final_amount or final_amount == 0 else "pending"
            else:
                booking_status = "waitlisted"

            ref = "WD" + uuid.uuid4().hex[:10].upper()
            inv = "INV-" + uuid.uuid4().hex[:8].upper()
            booking = Booking.objects.create(
                user=request.user,
                departure=departure,
                booking_reference=ref,
                group_type=group_type,
                adult_count=adult_count,
                child_count=child_count,
                passenger_count=passenger_count,
                passenger_details=request.data.get("passenger_details", []),
                selected_seats=selected_seats,
                boarding_point=request.data.get("boarding_point", ""),
                room_category=request.data.get("room_category", "standard"),
                meal_plan=request.data.get("meal_plan", "satvik_veg"),
                addon_services=request.data.get("addon_services", []),
                coupon_code=coupon_code,
                discount_amount=discount,
                loyalty_points_used=loyalty_pts,
                amount=final_amount,
                advance_paid=advance_paid,
                status=booking_status,
                qr_token=uuid.uuid4(),
                invoice_number=inv,
                special_requests=request.data.get("special_requests", ""),
            )

            SeatLock.objects.filter(departure=departure, user=request.user, released=False).update(released=True)
            for idx, p in enumerate(booking.passenger_details or []):
                name = p.get("name") if isinstance(p, dict) else str(p)
                seat = selected_seats[idx] if idx < len(selected_seats) else ""
                BoardingRecord.objects.create(
                    booking=booking,
                    passenger_name=name or f"Passenger {idx + 1}",
                    seat_number=seat,
                    boarding_point=booking.boarding_point,
                )

            if booking_status in ("confirmed", "pending"):
                award_loyalty_points(request.user, max(10, int(final_amount // 100)), f"Tour booking {ref}", ref)

            notify_user(
                request.user,
                f"Booking {booking_status.title()}: {ref}",
                f"Your booking for {pkg.title} ({passenger_count} pax) is {booking_status}. Amount: ₹{final_amount}.",
                channel="whatsapp",
                metadata={"booking_reference": ref},
            )
            log_audit(request.user, "booking_created", "Booking", booking.id, {"status": booking_status}, request)

        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        booking = self.get_object()
        if booking.status in ("cancelled", "refunded", "completed"):
            return Response({"detail": f"Cannot cancel a {booking.status} booking."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            dep = Departure.objects.select_for_update().get(pk=booking.departure_id)
            was_active = booking.status in ("pending", "confirmed")
            booking.status = "cancelled"
            booking.cancellation_reason = request.data.get("reason", "User requested cancellation")
            booking.refund_amount = booking.advance_paid
            booking.save(update_fields=["status", "cancellation_reason", "refund_amount", "updated_at"])

            if was_active:
                dep.available_seats = F("available_seats") + booking.passenger_count
                dep.save(update_fields=["available_seats", "updated_at"])
                dep.refresh_from_db()
                # Promote waitlisted booking if seats now fit
                waitlisted = (
                    Booking.objects.select_for_update()
                    .filter(departure=dep, status="waitlisted", passenger_count__lte=dep.available_seats)
                    .order_by("created_at")
                    .first()
                )
                if waitlisted:
                    dep.available_seats = F("available_seats") - waitlisted.passenger_count
                    dep.save(update_fields=["available_seats", "updated_at"])
                    waitlisted.status = "pending"
                    waitlisted.save(update_fields=["status", "updated_at"])
                    notify_user(
                        waitlisted.user,
                        "Waitlist Promoted!",
                        f"Seats are now available for {waitlisted.booking_reference}. Complete payment to confirm.",
                    )

            for payment in Payment.objects.filter(reference=booking.booking_reference, status="success"):
                Refund.objects.create(payment=payment, amount=payment.amount, reason=booking.cancellation_reason)

            notify_user(request.user, "Booking Cancelled", f"Booking {booking.booking_reference} has been cancelled.")
        return Response(BookingSerializer(booking).data)

    @action(detail=True, methods=["post"])
    def modify(self, request, pk=None):
        booking = self.get_object()
        for field in ("boarding_point", "room_category", "meal_plan", "special_requests", "passenger_details"):
            if field in request.data:
                setattr(booking, field, request.data[field])
        booking.save()
        return Response(BookingSerializer(booking).data)

    @action(detail=True, methods=["get"])
    def boarding_pass(self, request, pk=None):
        booking = self.get_object()
        return Response(
            {
                "booking_reference": booking.booking_reference,
                "qr_token": str(booking.qr_token),
                "package": booking.departure.package.title,
                "departure_at": booking.departure.departure_at,
                "return_at": booking.departure.return_at,
                "boarding_point": booking.boarding_point,
                "selected_seats": booking.selected_seats,
                "passenger_count": booking.passenger_count,
                "passenger_details": booking.passenger_details,
                "coordinator": booking.departure.coordinator_name,
                "coordinator_phone": booking.departure.coordinator_phone,
                "darshan_note": booking.departure.package.darshan_arrangements,
                "status": booking.status,
            }
        )

    @action(detail=True, methods=["get"])
    def invoice(self, request, pk=None):
        booking = self.get_object()
        return Response(
            {
                "invoice_number": booking.invoice_number or f"INV-{booking.booking_reference}",
                "booking_reference": booking.booking_reference,
                "customer": booking.user.username,
                "package": booking.departure.package.title,
                "adult_count": booking.adult_count,
                "child_count": booking.child_count,
                "discount_amount": str(booking.discount_amount),
                "total_amount": str(booking.amount),
                "advance_paid": str(booking.advance_paid),
                "balance_due": str(max(Decimal("0"), booking.amount - booking.advance_paid)),
                "status": booking.status,
                "issued_at": booking.created_at,
            }
        )


class ItineraryViewSet(viewsets.ModelViewSet):
    queryset = Itinerary.objects.all()
    serializer_class = ItinerarySerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("operator", "admin")
    filterset_fields = ["package"]


class TripReviewViewSet(viewsets.ModelViewSet):
    queryset = TripReview.objects.all()
    serializer_class = TripReviewSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def perform_create(self, serializer):
        booking = serializer.validated_data["booking"]
        if booking.user != self.request.user and not is_admin_user(self.request.user):
            raise serializers.ValidationError("You can only review your own booking.")
        serializer.save()


class TravelServiceListingViewSet(viewsets.ModelViewSet):
    queryset = TravelServiceListing.objects.filter(active=True)
    serializer_class = TravelServiceListingSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("operator", "admin")
    filterset_fields = ["service_type", "origin", "destination", "verified"]
    search_fields = ["title", "provider_name", "origin", "destination"]
    ordering_fields = ["price", "rating"]


class TravelServiceBookingViewSet(viewsets.ModelViewSet):
    serializer_class = TravelServiceBookingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return TravelServiceBooking.objects.all()
        return TravelServiceBooking.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        listing = serializer.validated_data["listing"]
        qty = serializer.validated_data.get("quantity", 1)
        total = listing.price * qty
        ref = "TRV" + uuid.uuid4().hex[:9].upper()
        booking = serializer.save(
            user=self.request.user, booking_reference=ref, total_amount=total, status="confirmed"
        )
        notify_user(
            self.request.user,
            f"Travel Booking Confirmed: {ref}",
            f"{listing.title} ({qty}x) booked for {booking.travel_date}. Total: ₹{total}",
        )


class CustomItineraryViewSet(viewsets.ModelViewSet):
    serializer_class = CustomItinerarySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return CustomItinerary.objects.all()
        return CustomItinerary.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        cities = serializer.validated_data.get("cities") or []
        plan = {
            "route": [serializer.validated_data.get("origin_city", "Delhi")] + cities,
            "days": [
                {"day": idx + 1, "city": c, "suggested_activity": f"Darshan & local exploration in {c}"}
                for idx, c in enumerate(cities)
            ],
        }
        serializer.save(user=self.request.user, plan_details=plan)
