from django.db import models
from django.conf import settings
from core.models import TimestampedModel


class Venue(TimestampedModel):
    name = models.CharField(max_length=160)
    address = models.TextField()
    city = models.CharField(max_length=100)
    capacity = models.PositiveIntegerField(default=100)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    amenities = models.JSONField(default=list, blank=True)
    verified = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class Event(TimestampedModel):
    organizer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="organized_events")
    title = models.CharField(max_length=180)
    category = models.CharField(max_length=80, default="bhajan_sandhya")
    description = models.TextField()
    venue = models.ForeignKey(Venue, on_delete=models.PROTECT, related_name="events")
    artists = models.ManyToManyField("music.Artist", blank=True, related_name="events")
    poster_url = models.URLField(blank=True)
    live_stream_url = models.URLField(blank=True)
    highlights = models.JSONField(default=list, blank=True)
    volunteers = models.JSONField(default=list, blank=True)
    cancellation_policy = models.TextField(blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    published = models.BooleanField(default=False)
    featured = models.BooleanField(default=False)

    def __str__(self):
        return self.title


class TicketType(TimestampedModel):
    TIER = [(x, x.title()) for x in ["general", "vip", "family", "group", "early_bird"]]
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="ticket_types")
    name = models.CharField(max_length=80)
    tier = models.CharField(max_length=30, choices=TIER, default="general")
    price = models.DecimalField(max_digits=10, decimal_places=2)
    capacity = models.PositiveIntegerField()
    sold = models.PositiveIntegerField(default=0)
    seat_numbered = models.BooleanField(default=False)

    @property
    def remaining(self):
        return max(0, self.capacity - self.sold)

    def __str__(self):
        return f"{self.event.title} - {self.name}"


class EventTicket(TimestampedModel):
    STATUS = [(x, x.replace("_", " ").title()) for x in ["pending", "paid", "cancelled", "refunded", "checked_in"]]
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name="tickets")
    ticket_type = models.ForeignKey(TicketType, on_delete=models.PROTECT, related_name="tickets")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="event_tickets")
    ticket_code = models.CharField(max_length=32, unique=True)
    qr_token = models.UUIDField(null=True, blank=True, unique=True)
    quantity = models.PositiveIntegerField(default=1)
    selected_seats = models.JSONField(default=list, blank=True)
    coupon_code = models.CharField(max_length=40, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS, default="pending")
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_in_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="scanned_tickets"
    )


class Sponsorship(TimestampedModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="sponsorships")
    sponsor_name = models.CharField(max_length=160)
    tier = models.CharField(max_length=60, default="gold")
    amount = models.DecimalField(max_digits=12, decimal_places=2)


class EventReview(TimestampedModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(default=5)
    comments = models.TextField(blank=True)

    class Meta:
        unique_together = ("event", "user")
