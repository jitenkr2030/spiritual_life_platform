from django.db import models
from django.conf import settings


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class PlatformSetting(TimestampedModel):
    key = models.CharField(max_length=100, unique=True)
    value = models.TextField(blank=True)
    description = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return self.key


class SupportTicket(TimestampedModel):
    STATUS = [(x, x.replace("_", " ").title()) for x in ["open", "in_progress", "resolved", "closed"]]
    CATEGORY = [
        (x, x.replace("_", " ").title())
        for x in [
            "booking_assistance",
            "modification",
            "refund",
            "complaint",
            "emergency",
            "lost_and_found",
            "general",
        ]
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="support_tickets")
    category = models.CharField(max_length=30, choices=CATEGORY, default="general")
    reference_code = models.CharField(max_length=60, blank=True)
    subject = models.CharField(max_length=180)
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS, default="open")
    priority = models.CharField(max_length=20, default="normal")
    resolution_notes = models.TextField(blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_tickets",
    )

    def __str__(self):
        return f"[{self.category}] {self.subject}"


class Notification(TimestampedModel):
    CHANNELS = [(x, x.replace("_", " ").title()) for x in ["in_app", "whatsapp", "email", "sms", "push"]]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=180)
    message = models.TextField()
    channel = models.CharField(max_length=30, choices=CHANNELS, default="in_app")
    delivery_status = models.CharField(max_length=30, default="sent")
    metadata = models.JSONField(default=dict, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class AuditLog(TimestampedModel):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_logs"
    )
    action = models.CharField(max_length=120)
    target_model = models.CharField(max_length=80)
    target_id = models.CharField(max_length=64, blank=True)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} on {self.target_model}:{self.target_id}"
