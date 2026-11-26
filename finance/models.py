from django.db import models
from django.conf import settings
from core.models import TimestampedModel


class Payment(TimestampedModel):
    STATUS = [(x, x.title()) for x in ["created", "pending", "success", "failed", "refunded"]]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payments")
    purpose = models.CharField(max_length=80)
    reference = models.CharField(max_length=80, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    provider = models.CharField(max_length=40, default="razorpay")
    provider_order_id = models.CharField(max_length=120, blank=True)
    provider_payment_id = models.CharField(max_length=120, blank=True)
    provider_signature = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="created")
    metadata = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f"{self.reference} ({self.status})"


class Refund(TimestampedModel):
    STATUS = [(x, x.title()) for x in ["requested", "approved", "processed", "rejected"]]
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=30, choices=STATUS, default="requested")
    processed_at = models.DateTimeField(null=True, blank=True)


class Coupon(TimestampedModel):
    DISCOUNT_TYPE = [(x, x.title()) for x in ["flat", "percent"]]
    VERTICAL = [(x, x.title()) for x in ["all", "tourism", "events", "marketplace"]]
    code = models.CharField(max_length=40, unique=True)
    discount_type = models.CharField(max_length=20, choices=DISCOUNT_TYPE, default="flat")
    discount_value = models.DecimalField(max_digits=10, decimal_places=2)
    min_order_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    applicable_vertical = models.CharField(max_length=20, choices=VERTICAL, default="all")
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    max_uses = models.PositiveIntegerField(default=100)
    uses = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.code


class CommissionRule(TimestampedModel):
    name = models.CharField(max_length=100)
    vertical = models.CharField(max_length=40)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=10)


class Payout(TimestampedModel):
    STATUS = [(x, x.title()) for x in ["pending", "processing", "settled", "failed"]]
    payee_name = models.CharField(max_length=160)
    payee_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="payouts"
    )
    vertical = models.CharField(max_length=40, default="tourism")
    reference = models.CharField(max_length=80, unique=True)
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    commission_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    period_label = models.CharField(max_length=60, blank=True)
    status = models.CharField(max_length=30, choices=STATUS, default="pending")
