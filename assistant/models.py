from django.db import models
from django.conf import settings
from core.models import TimestampedModel
class AssistantConversation(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=160, blank=True)
class AssistantMessage(TimestampedModel):
    conversation = models.ForeignKey(AssistantConversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=20, choices=[("user","User"),("assistant","Assistant")])
    content = models.TextField()
    citations = models.JSONField(default=list, blank=True)
class AIRecommendationLog(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    recommendation_type = models.CharField(max_length=60)
    input_summary = models.TextField(blank=True)
    output_summary = models.TextField(blank=True)
