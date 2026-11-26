from django.db import models
from django.conf import settings
from core.models import TimestampedModel
class Destination(TimestampedModel):
    name = models.CharField(max_length=160)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, default="India")
    description = models.TextField(blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    featured = models.BooleanField(default=False)
    def __str__(self): return self.name
class TourOperator(TimestampedModel):
    name = models.CharField(max_length=160)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    phone = models.CharField(max_length=25, blank=True)
    email = models.EmailField(blank=True)
    verified = models.BooleanField(default=False)
    commission_percent = models.DecimalField(max_digits=5, decimal_places=2, default=10)
    def __str__(self): return self.name
class TourPackage(TimestampedModel):
    CATEGORY = [(x,x.replace("_"," ").title()) for x in ["weekend","pilgrimage","jyotirlinga","char_dham","shakti_peeth","international","custom","festival"]]
    operator = models.ForeignKey(TourOperator, on_delete=models.PROTECT, related_name="packages")
    title = models.CharField(max_length=180)
    slug = models.SlugField(unique=True)
    category = models.CharField(max_length=30, choices=CATEGORY, default="weekend")
    description = models.TextField()
    departure_city = models.CharField(max_length=100, default="Delhi")
    duration_hours = models.PositiveIntegerField(default=36)
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    inclusions = models.TextField(blank=True)
    exclusions = models.TextField(blank=True)
    cancellation_policy = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    featured = models.BooleanField(default=False)
    destinations = models.ManyToManyField(Destination, through="PackageStop", related_name="packages")
    def __str__(self): return self.title
class PackageStop(TimestampedModel):
    package = models.ForeignKey(TourPackage, on_delete=models.CASCADE)
    destination = models.ForeignKey(Destination, on_delete=models.PROTECT)
    sequence = models.PositiveIntegerField(default=1)
    planned_hours = models.PositiveIntegerField(default=2)
    notes = models.TextField(blank=True)
    class Meta: ordering = ["sequence"]
class Departure(TimestampedModel):
    package = models.ForeignKey(TourPackage, on_delete=models.PROTECT, related_name="departures")
    departure_at = models.DateTimeField()
    return_at = models.DateTimeField()
    boarding_points = models.JSONField(default=list, blank=True)
    total_seats = models.PositiveIntegerField(default=40)
    available_seats = models.PositiveIntegerField(default=40)
    status = models.CharField(max_length=20, default="scheduled")
    def __str__(self): return f"{self.package.title} - {self.departure_at:%d %b %Y}"
class Vehicle(TimestampedModel):
    operator = models.ForeignKey(TourOperator, on_delete=models.CASCADE)
    registration_number = models.CharField(max_length=30, unique=True)
    vehicle_type = models.CharField(max_length=50, default="AC Pushback")
    seat_capacity = models.PositiveIntegerField(default=40)
    verified = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
class Hotel(TimestampedModel):
    name = models.CharField(max_length=160)
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE)
    category = models.CharField(max_length=40, default="standard")
    address = models.TextField(blank=True)
    contact_phone = models.CharField(max_length=25, blank=True)
    verified = models.BooleanField(default=False)
class Booking(TimestampedModel):
    STATUS = [(x,x.title()) for x in ["pending","confirmed","cancelled","completed","refunded","waitlisted"]]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="tour_bookings")
    departure = models.ForeignKey(Departure, on_delete=models.PROTECT, related_name="bookings")
    booking_reference = models.CharField(max_length=24, unique=True)
    passenger_count = models.PositiveIntegerField(default=1)
    passenger_details = models.JSONField(default=list)
    selected_seats = models.JSONField(default=list, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    advance_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS, default="pending")
    qr_token = models.UUIDField(null=True, blank=True, unique=True)
    special_requests = models.TextField(blank=True)
    def __str__(self): return self.booking_reference
class Itinerary(TimestampedModel):
    package = models.ForeignKey(TourPackage, on_delete=models.CASCADE)
    day_number = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=160)
    details = models.TextField(blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
class TripReview(TimestampedModel):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(default=5)
    comments = models.TextField(blank=True)
