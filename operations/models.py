from django.db import models
from django.conf import settings
from core.models import TimestampedModel
from tourism.models import Departure, Booking, Vehicle, Hotel


class TripAssignment(TimestampedModel):
    STATUS = [(x, x.replace("_", " ").title()) for x in ["assigned", "in_transit", "at_darshan", "completed", "cancelled"]]
    departure = models.OneToOneField(Departure, on_delete=models.CASCADE, related_name="trip_assignment")
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT)
    driver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="driving_assignments")
    tour_manager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="managed_trips")
    hotel = models.ForeignKey(Hotel, null=True, blank=True, on_delete=models.SET_NULL)
    meal_plan_notes = models.TextField(blank=True)
    darshan_status = models.CharField(max_length=60, default="scheduled")
    stops_status = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=30, choices=STATUS, default="assigned")
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Assignment: {self.departure}"


class BoardingRecord(TimestampedModel):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="boarding_records")
    passenger_name = models.CharField(max_length=140)
    seat_number = models.CharField(max_length=20, blank=True)
    boarding_point = models.CharField(max_length=160, blank=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_in_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)


class GPSLog(TimestampedModel):
    departure = models.ForeignKey(Departure, on_delete=models.CASCADE, related_name="gps_logs")
    latitude = models.DecimalField(max_digits=10, decimal_places=7)
    longitude = models.DecimalField(max_digits=10, decimal_places=7)
    speed_kmph = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    eta_minutes = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField()

    class Meta:
        ordering = ["-recorded_at"]


class TripIncident(TimestampedModel):
    TYPE = [(x, x.replace("_", " ").title()) for x in ["delay", "medical", "vehicle", "emergency", "lost_item", "other"]]
    departure = models.ForeignKey(Departure, on_delete=models.CASCADE, related_name="incidents")
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    incident_type = models.CharField(max_length=30, choices=TYPE, default="other")
    severity = models.CharField(max_length=20, default="medium")
    description = models.TextField()
    resolved = models.BooleanField(default=False)
    resolution_notes = models.TextField(blank=True)


class TripExpense(TimestampedModel):
    CATEGORY = [(x, x.title()) for x in ["fuel", "toll", "meals", "hotel", "parking", "other"]]
    STATUS = [(x, x.title()) for x in ["submitted", "approved", "reimbursed", "rejected"]]
    assignment = models.ForeignKey(TripAssignment, on_delete=models.CASCADE, related_name="expenses")
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    category = models.CharField(max_length=30, choices=CATEGORY, default="other")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="submitted")


class HotelCheckIn(TimestampedModel):
    assignment = models.ForeignKey(TripAssignment, on_delete=models.CASCADE, related_name="hotel_checkins")
    hotel = models.ForeignKey(Hotel, on_delete=models.PROTECT)
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE)
    room_numbers = models.CharField(max_length=120, blank=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_out_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=30, default="pending")
