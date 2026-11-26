from django.db import models
from django.conf import settings
from core.models import TimestampedModel


class Temple(TimestampedModel):
    name = models.CharField(max_length=180)
    deity = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default="India")
    description = models.TextField(blank=True)
    history = models.TextField(blank=True)
    religious_importance = models.TextField(blank=True)
    opening_hours = models.CharField(max_length=180, blank=True)
    dress_code = models.CharField(max_length=180, blank=True)
    parking_info = models.CharField(max_length=255, blank=True)
    accommodation_info = models.CharField(max_length=255, blank=True)
    accessibility_info = models.CharField(max_length=255, blank=True)
    visitor_guidelines = models.TextField(blank=True)
    darshan_info = models.TextField(blank=True)
    vip_darshan_info = models.TextField(blank=True)
    queue_status = models.CharField(max_length=120, default="Normal")
    official_booking_url = models.URLField(blank=True)
    live_stream_url = models.URLField(blank=True)
    virtual_tour_url = models.URLField(blank=True)
    photos = models.JSONField(default=list, blank=True)
    videos = models.JSONField(default=list, blank=True)
    festival_calendar = models.JSONField(default=list, blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    verified = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class TempleSchedule(TimestampedModel):
    SCHEDULE_TYPE = [(x, x.title()) for x in ["aarti", "darshan", "seva"]]
    temple = models.ForeignKey(Temple, on_delete=models.CASCADE, related_name="schedules")
    schedule_type = models.CharField(max_length=20, choices=SCHEDULE_TYPE, default="aarti")
    title = models.CharField(max_length=120)
    day_of_week = models.PositiveSmallIntegerField(default=0)
    start_time = models.TimeField()
    end_time = models.TimeField()
    notes = models.TextField(blank=True)


class TempleEvent(TimestampedModel):
    temple = models.ForeignKey(Temple, on_delete=models.CASCADE, related_name="events")
    title = models.CharField(max_length=160)
    event_type = models.CharField(max_length=60, default="festival")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    details = models.TextField(blank=True)


class TemplePartner(TimestampedModel):
    temple = models.OneToOneField(Temple, on_delete=models.CASCADE, related_name="partner")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_temples"
    )
    contact_name = models.CharField(max_length=120)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=25, blank=True)
    verified = models.BooleanField(default=False)

    def __str__(self):
        return f"Partner: {self.temple.name}"


class DarshanBookingRequest(TimestampedModel):
    SERVICE_TYPE = [
        (x, x.replace("_", " ").title())
        for x in ["darshan_assistance", "aarti_booking", "special_darshan", "prasad_booking"]
    ]
    STATUS = [(x, x.title()) for x in ["requested", "confirmed", "cancelled", "completed"]]
    temple = models.ForeignKey(Temple, on_delete=models.CASCADE, related_name="darshan_requests")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="darshan_requests")
    service_type = models.CharField(max_length=30, choices=SERVICE_TYPE, default="darshan_assistance")
    preferred_date = models.DateField()
    visitor_count = models.PositiveIntegerField(default=1)
    visitor_names = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True)
    reference_code = models.CharField(max_length=30, unique=True)
    status = models.CharField(max_length=20, choices=STATUS, default="requested")

    def __str__(self):
        return f"{self.reference_code} - {self.temple.name}"
