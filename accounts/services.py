from datetime import date, timedelta
from decimal import Decimal
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from accounts.models import UserProfile, LoyaltyAccount, LoyaltyTransaction, UserMembership


def ensure_user_account_records(user, role="customer", referred_by=None):
    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={"role": role, "referred_by": referred_by},
    )
    loyalty, _ = LoyaltyAccount.objects.get_or_create(user=user)
    return profile, loyalty


def award_loyalty_points(user, points: int, reason: str, reference_code: str = ""):
    if points <= 0:
        return None
    with transaction.atomic():
        account, _ = LoyaltyAccount.objects.select_for_update().get_or_create(user=user)
        account.points = F("points") + points
        account.save(update_fields=["points", "updated_at"])
        account.refresh_from_db()
        return LoyaltyTransaction.objects.create(
            account=account, points=points, reason=reason, reference_code=reference_code
        )


def redeem_loyalty_points(user, points: int, reason: str, reference_code: str = ""):
    if points <= 0:
        raise ValueError("Points to redeem must be positive.")
    with transaction.atomic():
        account, _ = LoyaltyAccount.objects.select_for_update().get_or_create(user=user)
        if account.points < points:
            raise ValueError("Insufficient loyalty points.")
        account.points = F("points") - points
        account.save(update_fields=["points", "updated_at"])
        account.refresh_from_db()
        return LoyaltyTransaction.objects.create(
            account=account, points=-points, reason=reason, reference_code=reference_code
        )


def get_active_membership_discount_percent(user) -> Decimal:
    today = timezone.localdate()
    active_sub = (
        UserMembership.objects.select_related("membership")
        .filter(user=user, status="active", starts_on__lte=today, ends_on__gte=today)
        .order_by("-membership__discount_percent")
        .first()
    )
    if active_sub:
        return active_sub.membership.discount_percent
    return Decimal("0")


def subscribe_user_membership(user, membership, auto_renew=False):
    today = date.today()
    ends_on = today + timedelta(days=membership.duration_days)
    UserMembership.objects.filter(user=user, status="active").update(status="superseded")
    return UserMembership.objects.create(
        user=user,
        membership=membership,
        starts_on=today,
        ends_on=ends_on,
        status="active",
        auto_renew=auto_renew,
    )
