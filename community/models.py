from django.db import models
from django.conf import settings
from core.models import TimestampedModel
class CommunityGroup(TimestampedModel):
    name = models.CharField(max_length=140)
    description = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    is_private = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="spiritual_groups", blank=True)
class Post(TimestampedModel):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    group = models.ForeignKey(CommunityGroup, null=True, blank=True, on_delete=models.SET_NULL)
    text = models.TextField()
    media = models.FileField(upload_to="community/", blank=True)
    is_approved = models.BooleanField(default=True)
class Comment(TimestampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    text = models.TextField()
class Follow(TimestampedModel):
    follower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="following")
    followed = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="followers")
    class Meta: unique_together = ("follower","followed")
class TravelGroup(TimestampedModel):
    title = models.CharField(max_length=160)
    destination = models.CharField(max_length=160)
    travel_date = models.DateField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="travel_groups", blank=True)
