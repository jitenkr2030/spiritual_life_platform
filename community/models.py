from django.db import models
from django.conf import settings
from core.models import TimestampedModel


class CommunityGroup(TimestampedModel):
    name = models.CharField(max_length=140)
    description = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    category = models.CharField(max_length=60, default="devotee_circle")
    is_private = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="spiritual_groups", blank=True)

    def __str__(self):
        return self.name


class Post(TimestampedModel):
    POST_TYPE = [
        (x, x.replace("_", " ").title())
        for x in ["post", "bhajan_video", "reel", "temple_checkin", "travel_experience"]
    ]
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="community_posts")
    group = models.ForeignKey(CommunityGroup, null=True, blank=True, on_delete=models.SET_NULL, related_name="posts")
    post_type = models.CharField(max_length=30, choices=POST_TYPE, default="post")
    temple = models.ForeignKey("temples.Temple", null=True, blank=True, on_delete=models.SET_NULL)
    location = models.CharField(max_length=140, blank=True)
    text = models.TextField()
    media = models.FileField(upload_to="community/", blank=True)
    media_url = models.URLField(blank=True)
    likes_count = models.PositiveIntegerField(default=0)
    is_approved = models.BooleanField(default=True)


class Comment(TimestampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    text = models.TextField()


class PostReaction(TimestampedModel):
    REACTION = [(x, x.title()) for x in ["like", "love", "pranam", "celebrate"]]
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    reaction_type = models.CharField(max_length=20, choices=REACTION, default="pranam")

    class Meta:
        unique_together = ("post", "user")


class Follow(TimestampedModel):
    follower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="following")
    followed = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="followers")

    class Meta:
        unique_together = ("follower", "followed")


class TravelGroup(TimestampedModel):
    title = models.CharField(max_length=160)
    origin_city = models.CharField(max_length=100, default="Delhi")
    destination = models.CharField(max_length=160)
    travel_date = models.DateField()
    max_members = models.PositiveIntegerField(default=20)
    description = models.TextField(blank=True)
    verified_trip = models.BooleanField(default=False)
    coordinator = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="coordinated_yatras"
    )
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="travel_groups", blank=True)

    def __str__(self):
        return f"{self.title} ({self.origin_city} -> {self.destination})"


class DirectMessage(TimestampedModel):
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages")
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="received_messages"
    )
    travel_group = models.ForeignKey(
        TravelGroup, null=True, blank=True, on_delete=models.CASCADE, related_name="messages"
    )
    community_group = models.ForeignKey(
        CommunityGroup, null=True, blank=True, on_delete=models.CASCADE, related_name="messages"
    )
    body = models.TextField()
    read_at = models.DateTimeField(null=True, blank=True)


class LiveAudioRoom(TimestampedModel):
    STATUS = [(x, x.title()) for x in ["scheduled", "live", "ended"]]
    title = models.CharField(max_length=160)
    host = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="hosted_audio_rooms")
    topic = models.CharField(max_length=140, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="live")
    stream_url = models.URLField(blank=True)
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="joined_audio_rooms", blank=True)


class SpiritualChallenge(TimestampedModel):
    title = models.CharField(max_length=160)
    description = models.TextField()
    target_days = models.PositiveIntegerField(default=21)
    reward_points = models.PositiveIntegerField(default=100)
    active = models.BooleanField(default=True)
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="spiritual_challenges", blank=True)


class ContentReport(TimestampedModel):
    STATUS = [(x, x.title()) for x in ["open", "reviewed", "action_taken", "dismissed"]]
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    post = models.ForeignKey(Post, null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    travel_group = models.ForeignKey(TravelGroup, null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS, default="open")
    moderator_notes = models.TextField(blank=True)
