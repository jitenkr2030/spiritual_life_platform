from rest_framework import serializers, viewsets, permissions
from tourism.models import Destination, TourPackage, Departure, Booking
from temples.models import Temple
from music.models import Artist, Track
from events.models import Event
from marketplace.models import Product
class ReadWriteSerializer(serializers.ModelSerializer):
    class Meta:
        fields = "__all__"
class DestinationSerializer(ReadWriteSerializer):
    class Meta(ReadWriteSerializer.Meta): model = Destination
class PackageSerializer(ReadWriteSerializer):
    class Meta(ReadWriteSerializer.Meta): model = TourPackage
class DepartureSerializer(ReadWriteSerializer):
    class Meta(ReadWriteSerializer.Meta): model = Departure
class BookingSerializer(ReadWriteSerializer):
    class Meta(ReadWriteSerializer.Meta): model = Booking
class TempleSerializer(ReadWriteSerializer):
    class Meta(ReadWriteSerializer.Meta): model = Temple
class ArtistSerializer(ReadWriteSerializer):
    class Meta(ReadWriteSerializer.Meta): model = Artist
class TrackSerializer(ReadWriteSerializer):
    class Meta(ReadWriteSerializer.Meta): model = Track
class EventSerializer(ReadWriteSerializer):
    class Meta(ReadWriteSerializer.Meta): model = Event
class ProductSerializer(ReadWriteSerializer):
    class Meta(ReadWriteSerializer.Meta): model = Product
class PublicOrAuthViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
class DestinationViewSet(PublicOrAuthViewSet):
    queryset = Destination.objects.all(); serializer_class = DestinationSerializer
    search_fields = ["name","state"]; ordering_fields = ["name","created_at"]
class PackageViewSet(PublicOrAuthViewSet):
    queryset = TourPackage.objects.filter(active=True); serializer_class = PackageSerializer
    search_fields = ["title","departure_city","description"]; filterset_fields = ["category","departure_city","featured"]
class DepartureViewSet(PublicOrAuthViewSet):
    queryset = Departure.objects.filter(status="scheduled"); serializer_class = DepartureSerializer
    filterset_fields = ["package"]
class BookingViewSet(viewsets.ModelViewSet):
    serializer_class = BookingSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self): return Booking.objects.filter(user=self.request.user)
    def perform_create(self, serializer):
        import uuid
        serializer.save(user=self.request.user, booking_reference="WD"+uuid.uuid4().hex[:10].upper(), qr_token=uuid.uuid4())
class TempleViewSet(PublicOrAuthViewSet):
    queryset = Temple.objects.filter(verified=True); serializer_class = TempleSerializer
    search_fields = ["name","city","state","deity"]
class ArtistViewSet(PublicOrAuthViewSet):
    queryset = Artist.objects.filter(verified=True); serializer_class = ArtistSerializer
    search_fields = ["stage_name","artist_type"]
class TrackViewSet(PublicOrAuthViewSet):
    queryset = Track.objects.filter(approved=True); serializer_class = TrackSerializer
    search_fields = ["title","category","language"]
class EventViewSet(PublicOrAuthViewSet):
    queryset = Event.objects.filter(published=True); serializer_class = EventSerializer
    search_fields = ["title","category"]
class ProductViewSet(PublicOrAuthViewSet):
    queryset = Product.objects.filter(active=True); serializer_class = ProductSerializer
    search_fields = ["name","category"]
