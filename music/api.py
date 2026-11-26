from django.db.models import F, Q
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from core.permissions import IsRoleOrReadOnly, is_admin_user
from core.services import notify_user
from music.models import Album, Artist, ArtistBooking, ListeningHistory, Playlist, Track, TrackFavorite


class ArtistSerializer(serializers.ModelSerializer):
    class Meta:
        model = Artist
        fields = "__all__"
        read_only_fields = ["owner", "verified"]


class AlbumSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source="artist.stage_name", read_only=True)

    class Meta:
        model = Album
        fields = "__all__"


class TrackSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source="artist.stage_name", read_only=True)

    class Meta:
        model = Track
        fields = "__all__"


class PlaylistSerializer(serializers.ModelSerializer):
    track_count = serializers.SerializerMethodField()

    class Meta:
        model = Playlist
        fields = "__all__"
        read_only_fields = ["user"]

    def get_track_count(self, obj):
        return obj.tracks.count()


class ListeningHistorySerializer(serializers.ModelSerializer):
    track_title = serializers.CharField(source="track.title", read_only=True)

    class Meta:
        model = ListeningHistory
        fields = "__all__"


class ArtistBookingSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source="artist.stage_name", read_only=True)

    class Meta:
        model = ArtistBooking
        fields = "__all__"
        read_only_fields = ["requester", "status"]


class ArtistViewSet(viewsets.ModelViewSet):
    queryset = Artist.objects.filter(verified=True)
    serializer_class = ArtistSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("artist", "admin")
    search_fields = ["stage_name", "artist_type", "languages"]
    filterset_fields = ["artist_type", "is_dj", "verified"]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class AlbumViewSet(viewsets.ModelViewSet):
    queryset = Album.objects.select_related("artist").all()
    serializer_class = AlbumSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("artist", "admin")
    filterset_fields = ["artist", "licensed"]


class TrackViewSet(viewsets.ModelViewSet):
    queryset = Track.objects.filter(approved=True).select_related("artist", "album").order_by("-play_count", "id")
    serializer_class = TrackSerializer
    permission_classes = [IsRoleOrReadOnly]
    allowed_roles = ("artist", "admin")
    search_fields = ["title", "category", "deity", "language", "artist__stage_name"]
    filterset_fields = ["category", "deity", "language", "artist", "is_premium"]
    ordering_fields = ["play_count", "created_at"]

    @action(detail=True, methods=["post"], permission_classes=[permissions.AllowAny])
    def play(self, request, pk=None):
        track = self.get_object()
        Track.objects.filter(pk=track.pk).update(play_count=F("play_count") + 1)
        track.refresh_from_db()
        if request.user.is_authenticated:
            ListeningHistory.objects.create(user=request.user, track=track)
        return Response(
            {
                "id": track.id,
                "title": track.title,
                "play_count": track.play_count,
                "stream_url": track.stream_url or (track.audio_file.url if track.audio_file else ""),
                "hls_manifest_url": track.hls_manifest_url,
            }
        )

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def favorite(self, request, pk=None):
        track = self.get_object()
        fav, created = TrackFavorite.objects.get_or_create(user=request.user, track=track)
        if not created:
            fav.delete()
            return Response({"favorited": False})
        return Response({"favorited": True})

    @action(detail=True, methods=["get"])
    def lyrics(self, request, pk=None):
        track = self.get_object()
        return Response({"id": track.id, "title": track.title, "language": track.language, "lyrics": track.lyrics})

    @action(detail=False, methods=["get"])
    def recommendations(self, request):
        deity = request.query_params.get("deity", "")
        qs = self.get_queryset()
        if deity:
            qs = qs.filter(Q(deity__icontains=deity) | Q(title__icontains=deity))
        return Response(TrackSerializer(qs.order_by("-play_count")[:10], many=True).data)

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def favorites(self, request):
        tracks = Track.objects.filter(favorited_by__user=request.user)
        return Response(TrackSerializer(tracks, many=True).data)


class PlaylistViewSet(viewsets.ModelViewSet):
    serializer_class = PlaylistSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        if self.request.user.is_authenticated:
            return Playlist.objects.filter(Q(is_public=True) | Q(user=self.request.user)).distinct()
        return Playlist.objects.filter(is_public=True)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def add_track(self, request, pk=None):
        playlist = self.get_object()
        if playlist.user != request.user and not is_admin_user(request.user):
            return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        track = Track.objects.filter(pk=request.data.get("track_id")).first()
        if not track:
            return Response({"detail": "Track not found."}, status=status.HTTP_404_NOT_FOUND)
        playlist.tracks.add(track)
        return Response(PlaylistSerializer(playlist).data)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def remove_track(self, request, pk=None):
        playlist = self.get_object()
        if playlist.user != request.user and not is_admin_user(request.user):
            return Response({"detail": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        track = Track.objects.filter(pk=request.data.get("track_id")).first()
        if track:
            playlist.tracks.remove(track)
        return Response(PlaylistSerializer(playlist).data)


class ListeningHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ListeningHistorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return ListeningHistory.objects.filter(user=self.request.user).select_related("track")[:50]


class ArtistBookingViewSet(viewsets.ModelViewSet):
    serializer_class = ArtistBookingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if is_admin_user(self.request.user):
            return ArtistBooking.objects.all()
        return ArtistBooking.objects.filter(Q(requester=self.request.user) | Q(artist__owner=self.request.user))

    def perform_create(self, serializer):
        booking = serializer.save(requester=self.request.user)
        notify_user(
            booking.artist.owner,
            "New Artist Booking Request",
            f"{booking.event_title} on {booking.event_date:%d %b %Y} at {booking.location}.",
        )

    @action(detail=True, methods=["post"])
    def respond(self, request, pk=None):
        booking = self.get_object()
        if booking.artist.owner != request.user and not is_admin_user(request.user):
            return Response({"detail": "Only the artist can respond."}, status=status.HTTP_403_FORBIDDEN)
        action_type = request.data.get("status", "confirmed")
        if action_type not in ("quoted", "confirmed", "rejected", "completed"):
            return Response({"detail": "Invalid status."}, status=status.HTTP_400_BAD_REQUEST)
        if "quoted_fee" in request.data:
            booking.quoted_fee = request.data["quoted_fee"]
        booking.status = action_type
        booking.save()
        notify_user(booking.requester, f"Artist Booking {action_type.title()}", f"{booking.artist.stage_name} updated {booking.event_title}.")
        return Response(ArtistBookingSerializer(booking).data)
