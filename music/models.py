from django.db import models
from django.conf import settings
from core.models import TimestampedModel
class Artist(TimestampedModel):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    stage_name = models.CharField(max_length=140)
    artist_type = models.CharField(max_length=40, default="singer")
    bio = models.TextField(blank=True)
    languages = models.CharField(max_length=180, blank=True)
    verified = models.BooleanField(default=False)
    booking_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    def __str__(self): return self.stage_name
class Album(TimestampedModel):
    title = models.CharField(max_length=180)
    artist = models.ForeignKey(Artist, on_delete=models.PROTECT, related_name="albums")
    release_date = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True)
    licensed = models.BooleanField(default=False)
class Track(TimestampedModel):
    title = models.CharField(max_length=180)
    artist = models.ForeignKey(Artist, on_delete=models.PROTECT, related_name="tracks")
    album = models.ForeignKey(Album, null=True, blank=True, on_delete=models.SET_NULL)
    category = models.CharField(max_length=80, default="bhajan")
    language = models.CharField(max_length=40, default="Hindi")
    audio_file = models.FileField(upload_to="music/", blank=True)
    duration_seconds = models.PositiveIntegerField(default=0)
    lyrics = models.TextField(blank=True)
    copyright_owner = models.CharField(max_length=180, blank=True)
    license_reference = models.CharField(max_length=180, blank=True)
    approved = models.BooleanField(default=False)
    def __str__(self): return self.title
class Playlist(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    is_public = models.BooleanField(default=False)
    tracks = models.ManyToManyField(Track, blank=True)
class ArtistBooking(TimestampedModel):
    artist = models.ForeignKey(Artist, on_delete=models.PROTECT)
    event_title = models.CharField(max_length=180)
    event_date = models.DateTimeField()
    location = models.CharField(max_length=180)
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    quoted_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=30, default="requested")
