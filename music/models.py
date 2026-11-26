from django.db import models
from django.conf import settings
from core.models import TimestampedModel


class Artist(TimestampedModel):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="artist_profiles")
    stage_name = models.CharField(max_length=140)
    artist_type = models.CharField(max_length=40, default="singer")
    bio = models.TextField(blank=True)
    languages = models.CharField(max_length=180, blank=True)
    profile_image = models.URLField(blank=True)
    is_dj = models.BooleanField(default=False)
    verified = models.BooleanField(default=False)
    booking_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        return self.stage_name


class Album(TimestampedModel):
    title = models.CharField(max_length=180)
    artist = models.ForeignKey(Artist, on_delete=models.PROTECT, related_name="albums")
    release_date = models.DateField(null=True, blank=True)
    cover_image = models.URLField(blank=True)
    description = models.TextField(blank=True)
    licensed = models.BooleanField(default=False)

    def __str__(self):
        return self.title


class Track(TimestampedModel):
    title = models.CharField(max_length=180)
    artist = models.ForeignKey(Artist, on_delete=models.PROTECT, related_name="tracks")
    album = models.ForeignKey(Album, null=True, blank=True, on_delete=models.SET_NULL, related_name="tracks")
    category = models.CharField(max_length=80, default="bhajan")
    deity = models.CharField(max_length=80, blank=True)
    language = models.CharField(max_length=40, default="Hindi")
    audio_file = models.FileField(upload_to="music/", blank=True)
    stream_url = models.URLField(blank=True)
    hls_manifest_url = models.URLField(blank=True)
    cover_image = models.URLField(blank=True)
    duration_seconds = models.PositiveIntegerField(default=0)
    lyrics = models.TextField(blank=True)
    copyright_owner = models.CharField(max_length=180, blank=True)
    license_reference = models.CharField(max_length=180, blank=True)
    play_count = models.PositiveIntegerField(default=0)
    is_premium = models.BooleanField(default=False)
    is_downloadable = models.BooleanField(default=False)
    approved = models.BooleanField(default=False)

    def __str__(self):
        return self.title


class Playlist(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="playlists")
    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    is_public = models.BooleanField(default=False)
    tracks = models.ManyToManyField(Track, blank=True, related_name="playlists")

    def __str__(self):
        return self.title


class TrackFavorite(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorite_tracks")
    track = models.ForeignKey(Track, on_delete=models.CASCADE, related_name="favorited_by")

    class Meta:
        unique_together = ("user", "track")


class ListeningHistory(TimestampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="listening_history")
    track = models.ForeignKey(Track, on_delete=models.CASCADE, related_name="listen_events")
    played_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-played_at"]


class ArtistBooking(TimestampedModel):
    STATUS = [(x, x.title()) for x in ["requested", "quoted", "confirmed", "rejected", "cancelled", "completed"]]
    artist = models.ForeignKey(Artist, on_delete=models.PROTECT, related_name="bookings")
    event_title = models.CharField(max_length=180)
    event_date = models.DateTimeField()
    location = models.CharField(max_length=180)
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="artist_bookings")
    quoted_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=30, choices=STATUS, default="requested")
