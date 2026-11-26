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
    def __str__(self): return self.key
class SupportTicket(TimestampedModel):
    STATUS = [(x,x.title()) for x in ["open","in_progress","resolved","closed"]]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    subject = models.CharField(max_length=180)
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS, default="open")
    priority = models.CharField(max_length=20, default="normal")
    def __str__(self): return self.subject
class Notification(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=180)
    message = models.TextField()
    channel = models.CharField(max_length=30, default="in_app")
    read_at = models.DateTimeField(null=True, blank=True)
    def __str__(self): return self.title
