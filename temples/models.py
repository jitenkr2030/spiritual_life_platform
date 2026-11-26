from django.db import models
from core.models import TimestampedModel
class Temple(TimestampedModel):
    name = models.CharField(max_length=180)
    deity = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default="India")
    description = models.TextField(blank=True)
    history = models.TextField(blank=True)
    opening_hours = models.CharField(max_length=180, blank=True)
    visitor_guidelines = models.TextField(blank=True)
    official_booking_url = models.URLField(blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    verified = models.BooleanField(default=False)
    def __str__(self): return self.name
class TempleSchedule(TimestampedModel):
    temple = models.ForeignKey(Temple, on_delete=models.CASCADE, related_name="schedules")
    title = models.CharField(max_length=120)
    day_of_week = models.PositiveSmallIntegerField(default=0)
    start_time = models.TimeField()
    end_time = models.TimeField()
    notes = models.TextField(blank=True)
class TempleEvent(TimestampedModel):
    temple = models.ForeignKey(Temple, on_delete=models.CASCADE)
    title = models.CharField(max_length=160)
    starts_at = models.DateTimeField()
    details = models.TextField(blank=True)
class TemplePartner(TimestampedModel):
    temple = models.OneToOneField(Temple, on_delete=models.CASCADE)
    contact_name = models.CharField(max_length=120)
    contact_email = models.EmailField()
    verified = models.BooleanField(default=False)
