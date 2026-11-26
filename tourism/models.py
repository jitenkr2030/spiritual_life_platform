from django.db import models
from django.conf import settings
from core.models import TimestampedModel


class Destination(TimestampedModel):
    name = models.CharField(max_length=160)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, default="India")
    description = models.TextField(blank=True)
    image_url = models.URLField(blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    featured = models.BooleanField(default=False)
    is_trending = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class TourOperator(TimestampedModel):
    name = models.CharField(max_length=160)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="operated_agencies")
    phone = models.CharField(max_length=25, blank=True)
    email = models.EmailField(blank=True)
    gst_number = models.CharField(max_length=30, blank=True)
    license_number = models.CharField(max_length=60, blank=True)
    white_label_domain = models.CharField(max_length=160, blank=True)
    b2b_enabled = models.BooleanField(default=False)
    subscription_plan = models.CharField(max_length=40, default="standard")
    verified = models.BooleanField(default=False)
    commission_percent = models.DecimalField(max_digits=5, decimal_places=2, default=10)

    def __str__(self):
        return self.name


class TourPackage(TimestampedModel):
    CATEGORY = [
        (x, x.replace("_", " ").title())
        for x in [
            "weekend",
            "pilgrimage",
            "jyotirlinga",
            "char_dham",
            "shakti_peeth",
            "international",
            "custom",
            "festival",
        ]
    ]
    operator = models.ForeignKey(TourOperator, on_delete=models.PROTECT, related_name="packages")
    title = models.CharField(max_length=180)
    slug = models.SlugField(unique=True)
    category = models.CharField(max_length=30, choices=CATEGORY, default="weekend")
    description = models.TextField()
    departure_city = models.CharField(max_length=100, default="Delhi")
    duration_hours = models.PositiveIntegerField(default=36)
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    child_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    bus_type = models.CharField(max_length=80, default="AC Volvo Pushback")
    seat_configuration = models.CharField(max_length=40, default="2x2 Semi-Sleeper")
    hotel_included = models.BooleanField(default=True)
    meals_included = models.BooleanField(default=True)
    darshan_arrangements = models.TextField(
        blank=True,
        default="Planned darshan assistance and queue coordination (subject to temple trust access).",
    )
    local_transport = models.CharField(max_length=180, blank=True)
    insurance_details = models.CharField(max_length=255, blank=True)
    inclusions = models.TextField(blank=True)
    exclusions = models.TextField(blank=True)
    cancellation_policy = models.TextField(blank=True)
    special_instructions = models.TextField(blank=True)
    media_urls = models.JSONField(default=list, blank=True)
    spiritual_interest = models.CharField(max_length=100, blank=True)
    ladies_only = models.BooleanField(default=False)
    senior_friendly = models.BooleanField(default=True)
    family_friendly = models.BooleanField(default=True)
    is_festival_special = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    featured = models.BooleanField(default=False)
    destinations = models.ManyToManyField(Destination, through="PackageStop", related_name="packages")

    def __str__(self):
        return self.title


class PackageStop(TimestampedModel):
    package = models.ForeignKey(TourPackage, on_delete=models.CASCADE, related_name="stops")
    destination = models.ForeignKey(Destination, on_delete=models.PROTECT)
    sequence = models.PositiveIntegerField(default=1)
    planned_hours = models.PositiveIntegerField(default=2)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["sequence"]


class Departure(TimestampedModel):
    STATUS = [(x, x.title()) for x in ["scheduled", "closed", "departed", "completed", "cancelled"]]
    package = models.ForeignKey(TourPackage, on_delete=models.PROTECT, related_name="departures")
    departure_at = models.DateTimeField()
    return_at = models.DateTimeField()
    boarding_points = models.JSONField(default=list, blank=True)
    total_seats = models.PositiveIntegerField(default=40)
    available_seats = models.PositiveIntegerField(default=40)
    bus_count = models.PositiveIntegerField(default=1)
    booking_closes_at = models.DateTimeField(null=True, blank=True)
    price_override = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    coordinator_name = models.CharField(max_length=120, blank=True)
    coordinator_phone = models.CharField(max_length=25, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="scheduled")

    def __str__(self):
        return f"{self.package.title} - {self.departure_at:%d %b %Y}"


class Vehicle(TimestampedModel):
    operator = models.ForeignKey(TourOperator, on_delete=models.CASCADE, related_name="vehicles")
    registration_number = models.CharField(max_length=30, unique=True)
    vehicle_type = models.CharField(max_length=50, default="AC Pushback")
    seat_capacity = models.PositiveIntegerField(default=40)
    seat_layout = models.JSONField(default=dict, blank=True)
    amenities = models.JSONField(default=list, blank=True)
    verified = models.BooleanField(default=False)
    active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.registration_number} ({self.vehicle_type})"


class Hotel(TimestampedModel):
    name = models.CharField(max_length=160)
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE, related_name="hotels")
    category = models.CharField(max_length=40, default="standard")
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2, default=1500)
    rooms_available = models.PositiveIntegerField(default=20)
    address = models.TextField(blank=True)
    contact_phone = models.CharField(max_length=25, blank=True)
    amenities = models.JSONField(default=list, blank=True)
    verified = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class SeatLock(TimestampedModel):
    departure = models.ForeignKey(Departure, on_delete=models.CASCADE, related_name="seat_locks")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    seats = models.JSONField(default=list)
    expires_at = models.DateTimeField()
    released = models.BooleanField(default=False)

    def __str__(self):
        return f"Lock {self.seats} on {self.departure_id}"


class Booking(TimestampedModel):
    STATUS = [(x, x.title()) for x in ["pending", "confirmed", "cancelled", "completed", "refunded", "waitlisted"]]
    GROUP_TYPE = [
        (x, x.replace("_", " ").title())
        for x in [
            "individual",
            "family",
            "ladies_group",
            "senior_group",
            "corporate",
            "school_college",
            "religious_org",
            "private_bus",
        ]
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="tour_bookings")
    departure = models.ForeignKey(Departure, on_delete=models.PROTECT, related_name="bookings")
    booking_reference = models.CharField(max_length=24, unique=True)
    group_type = models.CharField(max_length=30, choices=GROUP_TYPE, default="individual")
    adult_count = models.PositiveIntegerField(default=1)
    child_count = models.PositiveIntegerField(default=0)
    passenger_count = models.PositiveIntegerField(default=1)
    passenger_details = models.JSONField(default=list)
    selected_seats = models.JSONField(default=list, blank=True)
    boarding_point = models.CharField(max_length=160, blank=True)
    room_category = models.CharField(max_length=60, default="standard")
    meal_plan = models.CharField(max_length=60, default="satvik_veg")
    addon_services = models.JSONField(default=list, blank=True)
    coupon_code = models.CharField(max_length=40, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    loyalty_points_used = models.PositiveIntegerField(default=0)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    advance_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS, default="pending")
    qr_token = models.UUIDField(null=True, blank=True, unique=True)
    invoice_number = models.CharField(max_length=40, blank=True)
    special_requests = models.TextField(blank=True)
    cancellation_reason = models.TextField(blank=True)
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def __str__(self):
        return self.booking_reference


class Itinerary(TimestampedModel):
    package = models.ForeignKey(TourPackage, on_delete=models.CASCADE, related_name="itineraries")
    day_number = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=160)
    details = models.TextField(blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)

    class Meta:
        ordering = ["day_number", "start_time"]


class TripReview(TimestampedModel):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="review")
    rating = models.PositiveSmallIntegerField(default=5)
    comments = models.TextField(blank=True)


class TravelServiceListing(TimestampedModel):
    SERVICE_TYPE = [
        (x, x.replace("_", " ").title())
        for x in [
            "bus",
            "train",
            "flight",
            "hotel",
            "dharamshala",
            "taxi",
            "helicopter",
            "local_guide",
            "insurance",
            "prasad_delivery",
        ]
    ]
    service_type = models.CharField(max_length=30, choices=SERVICE_TYPE)
    title = models.CharField(max_length=180)
    provider_name = models.CharField(max_length=160)
    origin = models.CharField(max_length=120, blank=True)
    destination = models.CharField(max_length=120)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    details = models.JSONField(default=dict, blank=True)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=4.5)
    verified = models.BooleanField(default=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return f"[{self.service_type}] {self.title}"


class TravelServiceBooking(TimestampedModel):
    STATUS = [(x, x.title()) for x in ["pending", "confirmed", "cancelled", "completed"]]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="travel_service_bookings")
    listing = models.ForeignKey(TravelServiceListing, on_delete=models.PROTECT, related_name="bookings")
    travel_date = models.DateField()
    quantity = models.PositiveIntegerField(default=1)
    passenger_details = models.JSONField(default=list, blank=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    booking_reference = models.CharField(max_length=30, unique=True)
    status = models.CharField(max_length=20, choices=STATUS, default="confirmed")
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.booking_reference


class CustomItinerary(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="custom_itineraries")
    title = models.CharField(max_length=180)
    origin_city = models.CharField(max_length=100, default="Delhi")
    cities = models.JSONField(default=list)
    start_date = models.DateField()
    end_date = models.DateField()
    budget = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    travelers_count = models.PositiveIntegerField(default=1)
    preferences = models.JSONField(default=dict, blank=True)
    plan_details = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, default="draft")

    def __str__(self):
        return self.title
