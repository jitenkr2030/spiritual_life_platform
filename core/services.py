import os
import logging
import requests
from django.utils import timezone
from core.models import Notification, AuditLog

logger = logging.getLogger(__name__)


def log_audit(actor, action, target_model, target_id="", details=None, request=None):
    ip = None
    if request is not None:
        ip = request.META.get("REMOTE_ADDR")
    return AuditLog.objects.create(
        actor=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
        action=action,
        target_model=target_model,
        target_id=str(target_id),
        details=details or {},
        ip_address=ip,
    )


def send_whatsapp_message(phone: str, text: str) -> dict:
    """
    Dispatches a WhatsApp message via WhatsApp Business Cloud API when configured;
    otherwise returns a simulated delivery payload for safe local/dev operation.
    """
    token = os.getenv("WHATSAPP_API_TOKEN", "").strip()
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    if not token or not phone_id or not phone:
        return {"delivered": False, "mode": "simulated", "reason": "whatsapp_not_configured"}
    url = f"https://graph.facebook.com/v20.0/{phone_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {"body": text},
    }
    try:
        resp = requests.post(
            url,
            json=payload,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            timeout=10,
        )
        return {"delivered": resp.ok, "mode": "live", "status_code": resp.status_code}
    except Exception as exc:
        logger.warning("WhatsApp API error: %s", exc)
        return {"delivered": False, "mode": "live_error", "error": str(exc)}


def notify_user(user, title: str, message: str, channel: str = "in_app", metadata: dict | None = None):
    """Creates an in-app Notification and optionally dispatches WhatsApp if requested."""
    delivery_status = "sent"
    meta = dict(metadata or {})
    if channel == "whatsapp":
        phone = getattr(getattr(user, "profile", None), "phone", "")
        res = send_whatsapp_message(phone, f"{title}\n{message}")
        meta["whatsapp"] = res
        delivery_status = "sent" if res.get("delivered") else res.get("mode", "simulated")
    return Notification.objects.create(
        user=user,
        title=title,
        message=message,
        channel=channel,
        delivery_status=delivery_status,
        metadata=meta,
    )


def mark_notification_read(notification: Notification):
    if not notification.read_at:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at", "updated_at"])
    return notification
