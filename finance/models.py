from django.db import models
from django.conf import settings
from core.models import TimestampedModel
class Payment(TimestampedModel):
    STATUS = [(x,x.title()) for x in ["created","pending","success","failed","refunded"]]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    purpose = models.CharField(max_length=80)
    reference = models.CharField(max_length=80, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    provider = models.CharField(max_length=40, default="manual")
    provider_payment_id = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="created")
class Refund(TimestampedModel):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=30, default="requested")
class Coupon(TimestampedModel):
    code = models.CharField(max_length=40, unique=True)
    discount_type = models.CharField(max_length=20, default="flat")
    discount_value = models.DecimalField(max_digits=10, decimal_places=2)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    max_uses = models.PositiveIntegerField(default=100)
    uses = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
class CommissionRule(TimestampedModel):
    name = models.CharField(max_length=100)
    vertical = models.CharField(max_length=40)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=10)
class Payout(TimestampedModel):
    payee_name = models.CharField(max_length=160)
    reference = models.CharField(max_length=80)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=30, default="pending")
