from rest_framework.routers import DefaultRouter
from core.api import (DestinationViewSet, PackageViewSet, DepartureViewSet, BookingViewSet,
 TempleViewSet, ArtistViewSet, TrackViewSet, EventViewSet, ProductViewSet)
router = DefaultRouter()
router.register("destinations", DestinationViewSet)
router.register("tour-packages", PackageViewSet)
router.register("departures", DepartureViewSet)
router.register("bookings", BookingViewSet, basename="booking")
router.register("temples", TempleViewSet)
router.register("artists", ArtistViewSet)
router.register("tracks", TrackViewSet)
router.register("events", EventViewSet)
router.register("products", ProductViewSet)
urlpatterns = router.urls
