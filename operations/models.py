from django.db import models
from django.conf import settings
from core.models import TimestampedModel
from tourism.models import Departure, Booking, Vehicle
class TripAssignment(TimestampedModel):
    departure = models.OneToOneField(Departure, on_delete=models.CASCADE)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT)
    driver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="driving_assignments")
    tour_manager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="managed_trips")
    status = models.CharField(max_length=30, default="assigned")
class BoardingRecord(TimestampedModel):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE)
    passenger_name = models.CharField(max_length=140)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_in_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
class GPSLog(TimestampedModel):
    departure = models.ForeignKey(Departure, on_delete=models.CASCADE)
    latitude = models.DecimalField(max_digits=10, decimal_places=7)
    longitude = models.DecimalField(max_digits=10, decimal_places=7)
    recorded_at = models.DateTimeField()
class TripIncident(TimestampedModel):
    departure = models.ForeignKey(Departure, on_delete=models.CASCADE)
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    severity = models.CharField(max_length=20, default="medium")
    description = models.TextField()
    resolved = models.BooleanField(default=False)
