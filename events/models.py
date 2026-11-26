from django.db import models
from django.conf import settings
from core.models import TimestampedModel
class Venue(TimestampedModel):
    name = models.CharField(max_length=160)
    address = models.TextField()
    city = models.CharField(max_length=100)
    capacity = models.PositiveIntegerField(default=100)
    verified = models.BooleanField(default=False)
    def __str__(self): return self.name
class Event(TimestampedModel):
    organizer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=180)
    category = models.CharField(max_length=80, default="bhajan_sandhya")
    description = models.TextField()
    venue = models.ForeignKey(Venue, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    published = models.BooleanField(default=False)
    featured = models.BooleanField(default=False)
    def __str__(self): return self.title
class TicketType(TimestampedModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="ticket_types")
    name = models.CharField(max_length=80)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    capacity = models.PositiveIntegerField()
    sold = models.PositiveIntegerField(default=0)
class EventTicket(TimestampedModel):
    STATUS = [(x,x.title()) for x in ["pending","paid","cancelled","refunded","checked_in"]]
    event = models.ForeignKey(Event, on_delete=models.PROTECT)
    ticket_type = models.ForeignKey(TicketType, on_delete=models.PROTECT)
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    ticket_code = models.CharField(max_length=32, unique=True)
    quantity = models.PositiveIntegerField(default=1)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS, default="pending")
class Sponsorship(TimestampedModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    sponsor_name = models.CharField(max_length=160)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
