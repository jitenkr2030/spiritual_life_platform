from django.db import models
from django.conf import settings
from core.models import TimestampedModel
class UserProfile(TimestampedModel):
    ROLE = [(x,x.replace("_"," ").title()) for x in ["customer","operator","organizer","artist","temple_manager","driver","tour_manager","seller","admin"]]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=30, choices=ROLE, default="customer")
    phone = models.CharField(max_length=20, blank=True)
    city = models.CharField(max_length=100, blank=True)
    preferred_language = models.CharField(max_length=30, default="English")
    emergency_contact = models.CharField(max_length=30, blank=True)
    verified = models.BooleanField(default=False)
    def __str__(self): return f"{self.user} ({self.role})"
class Membership(TimestampedModel):
    name = models.CharField(max_length=80)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    duration_days = models.PositiveIntegerField(default=365)
    benefits = models.TextField(blank=True)
    active = models.BooleanField(default=True)
class UserMembership(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    membership = models.ForeignKey(Membership, on_delete=models.PROTECT)
    starts_on = models.DateField()
    ends_on = models.DateField()
    status = models.CharField(max_length=20, default="active")
class LoyaltyAccount(TimestampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    points = models.IntegerField(default=0)
class LoyaltyTransaction(TimestampedModel):
    account = models.ForeignKey(LoyaltyAccount, on_delete=models.CASCADE)
    points = models.IntegerField()
    reason = models.CharField(max_length=180)
