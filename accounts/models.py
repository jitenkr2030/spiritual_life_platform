import uuid
from django.db import models
from django.conf import settings
from core.models import TimestampedModel


def default_referral_code():
    return "SLP" + uuid.uuid4().hex[:7].upper()


class UserProfile(TimestampedModel):
    ROLE = [
        (x, x.replace("_", " ").title())
        for x in [
            "customer",
            "operator",
            "organizer",
            "artist",
            "temple_manager",
            "driver",
            "tour_manager",
            "seller",
            "admin",
        ]
    ]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=30, choices=ROLE, default="customer")
    phone = models.CharField(max_length=20, blank=True)
    city = models.CharField(max_length=100, blank=True)
    preferred_language = models.CharField(max_length=30, default="English")
    emergency_contact = models.CharField(max_length=30, blank=True)
    referral_code = models.CharField(max_length=20, unique=True, default=default_referral_code)
    referred_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="referrals"
    )
    date_of_birth = models.DateField(null=True, blank=True)
    anniversary_date = models.DateField(null=True, blank=True)
    family_preferences = models.JSONField(default=dict, blank=True)
    verified = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user} ({self.role})"


class Membership(TimestampedModel):
    name = models.CharField(max_length=80)
    plan_code = models.CharField(max_length=40, unique=True, default="free")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    duration_days = models.PositiveIntegerField(default=365)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    benefits = models.TextField(blank=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class UserMembership(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    membership = models.ForeignKey(Membership, on_delete=models.PROTECT)
    starts_on = models.DateField()
    ends_on = models.DateField()
    status = models.CharField(max_length=20, default="active")
    auto_renew = models.BooleanField(default=False)


class LoyaltyAccount(TimestampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="loyalty_account")
    points = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.user} ({self.points} pts)"


class LoyaltyTransaction(TimestampedModel):
    account = models.ForeignKey(LoyaltyAccount, on_delete=models.CASCADE, related_name="transactions")
    points = models.IntegerField()
    reason = models.CharField(max_length=180)
    reference_code = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["-created_at"]


class ReferralReward(TimestampedModel):
    referrer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="referral_rewards")
    referred_user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="referral_reward_received"
    )
    points_awarded = models.PositiveIntegerField(default=100)
    status = models.CharField(max_length=20, default="credited")
