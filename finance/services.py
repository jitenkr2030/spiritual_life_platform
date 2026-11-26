import hashlib
import hmac
import os
import uuid
from decimal import Decimal
import requests
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from finance.models import Coupon, Payment


def validate_and_apply_coupon(code: str, subtotal: Decimal, vertical: str = "all", consume: bool = False):
    if not code:
        return Decimal("0"), None
    now = timezone.now()
    with transaction.atomic():
        qs = Coupon.objects.select_for_update() if consume else Coupon.objects
        coupon = qs.filter(code__iexact=code.strip(), active=True).first()
        if not coupon:
            raise ValueError("Invalid or inactive coupon code.")
        if coupon.valid_from > now or coupon.valid_until < now:
            raise ValueError("Coupon has expired or is not yet active.")
        if coupon.uses >= coupon.max_uses:
            raise ValueError("Coupon usage limit reached.")
        if coupon.applicable_vertical not in ("all", vertical):
            raise ValueError(f"Coupon is only valid for {coupon.applicable_vertical}.")
        if subtotal < coupon.min_order_amount:
            raise ValueError(f"Minimum order amount of ₹{coupon.min_order_amount} required.")
        if coupon.discount_type == "percent":
            discount = (subtotal * coupon.discount_value / Decimal("100")).quantize(Decimal("0.01"))
        else:
            discount = min(subtotal, coupon.discount_value)
        if consume:
            coupon.uses = F("uses") + 1
            coupon.save(update_fields=["uses", "updated_at"])
        return discount, coupon


def create_payment_order(user, purpose: str, amount: Decimal, reference: str, metadata: dict | None = None) -> Payment:
    key_id = os.getenv("RAZORPAY_KEY_ID", "").strip()
    key_secret = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
    provider_order_id = f"order_sim_{uuid.uuid4().hex[:12]}"
    mode = "simulated"
    if key_id and key_secret:
        try:
            resp = requests.post(
                "https://api.razorpay.com/v1/orders",
                auth=(key_id, key_secret),
                json={"amount": int(amount * 100), "currency": "INR", "receipt": reference},
                timeout=10,
            )
            if resp.ok:
                provider_order_id = resp.json().get("id", provider_order_id)
                mode = "razorpay_live"
        except Exception:
            mode = "razorpay_fallback_simulated"

    meta = dict(metadata or {})
    meta["mode"] = mode
    return Payment.objects.create(
        user=user,
        purpose=purpose,
        reference=reference,
        amount=amount,
        provider="razorpay",
        provider_order_id=provider_order_id,
        status="pending",
        metadata=meta,
    )


def verify_payment_signature(payment: Payment, provider_payment_id: str, signature: str = "") -> bool:
    key_secret = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
    if key_secret and payment.metadata.get("mode") == "razorpay_live":
        body = f"{payment.provider_order_id}|{provider_payment_id}".encode()
        expected = hmac.new(key_secret.encode(), body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)
    # In sandbox/dev mode without live Razorpay secret, accept non-empty simulated payment id
    return bool(provider_payment_id)
