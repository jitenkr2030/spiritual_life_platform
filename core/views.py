from django.apps import apps
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from accounts.services import ensure_user_account_records
from community.models import CommunityGroup, LiveAudioRoom, Post, SpiritualChallenge, TravelGroup
from events.models import Event, EventTicket
from marketplace.models import DonationCampaign, Order, Product
from music.models import Artist, Playlist, Track
from temples.models import Temple
from tourism.models import Booking, Departure, TourPackage, TravelServiceListing


def home(request):
    context = {
        "featured_packages": TourPackage.objects.filter(active=True).order_by("-featured", "base_price")[:6],
        "featured_events": Event.objects.filter(published=True).select_related("venue").order_by("starts_at")[:4],
        "featured_temples": Temple.objects.filter(verified=True)[:4],
        "featured_tracks": Track.objects.filter(approved=True).select_related("artist")[:4],
    }
    return render(request, "home.html", context)


def tours_portal(request):
    q = request.GET.get("q", "").strip()
    cat = request.GET.get("category", "").strip()
    city = request.GET.get("departure_city", "").strip()
    packages = TourPackage.objects.filter(active=True).select_related("operator").prefetch_related("departures", "stops__destination")
    if q:
        packages = packages.filter(title__icontains=q) | packages.filter(description__icontains=q)
    if cat:
        packages = packages.filter(category=cat)
    if city:
        packages = packages.filter(departure_city__icontains=city)
    services = TravelServiceListing.objects.filter(active=True)[:12]
    return render(
        request,
        "tours.html",
        {
            "packages": packages.distinct(),
            "services": services,
            "query": q,
            "selected_category": cat,
            "selected_city": city,
        },
    )


def temples_portal(request):
    q = request.GET.get("q", "").strip()
    temples = Temple.objects.filter(verified=True).prefetch_related("schedules", "events")
    if q:
        temples = temples.filter(name__icontains=q) | temples.filter(city__icontains=q) | temples.filter(deity__icontains=q)
    return render(request, "temples.html", {"temples": temples.distinct(), "query": q})


def music_portal(request):
    deity = request.GET.get("deity", "").strip()
    tracks = Track.objects.filter(approved=True).select_related("artist", "album")
    if deity:
        tracks = tracks.filter(deity__icontains=deity)
    artists = Artist.objects.filter(verified=True)[:12]
    playlists = Playlist.objects.filter(is_public=True)[:6]
    return render(request, "music.html", {"tracks": tracks, "artists": artists, "playlists": playlists, "deity": deity})


def events_portal(request):
    events = Event.objects.filter(published=True).select_related("venue").prefetch_related("ticket_types", "artists")
    return render(request, "events.html", {"events": events})


def community_portal(request):
    posts = Post.objects.filter(is_approved=True).select_related("author", "temple")[:20]
    yatra_groups = TravelGroup.objects.all().order_by("travel_date")[:12]
    groups = CommunityGroup.objects.all()[:8]
    rooms = LiveAudioRoom.objects.filter(status="live")[:6]
    challenges = SpiritualChallenge.objects.filter(active=True)[:6]
    return render(
        request,
        "community.html",
        {
            "posts": posts,
            "yatra_groups": yatra_groups,
            "groups": groups,
            "rooms": rooms,
            "challenges": challenges,
        },
    )


def marketplace_portal(request):
    products = Product.objects.filter(active=True).select_related("seller")[:24]
    campaigns = DonationCampaign.objects.filter(active=True)[:12]
    return render(request, "marketplace.html", {"products": products, "campaigns": campaigns})


@login_required
def assistant_portal(request):
    return render(request, "assistant.html")


@login_required
def dashboard(request):
    profile, loyalty = ensure_user_account_records(request.user)
    counts = {}
    for model_name, label in [
        ("tourism.TourPackage", "Tour packages"),
        ("tourism.Booking", "Tour bookings"),
        ("temples.Temple", "Temples"),
        ("music.Track", "Music tracks"),
        ("events.Event", "Events"),
        ("marketplace.Product", "Products"),
        ("community.TravelGroup", "Yatra groups"),
        ("marketplace.Donation", "Donations"),
    ]:
        try:
            counts[label] = apps.get_model(model_name).objects.count()
        except Exception:
            counts[label] = 0

    context = {
        "counts": counts,
        "profile": profile,
        "loyalty": loyalty,
        "my_bookings": Booking.objects.filter(user=request.user).select_related("departure__package")[:10],
        "my_tickets": EventTicket.objects.filter(buyer=request.user).select_related("event", "ticket_type")[:10],
        "my_orders": Order.objects.filter(user=request.user)[:10],
        "upcoming_departures": Departure.objects.filter(status="scheduled").select_related("package")[:6],
    }
    return render(request, "dashboard.html", context)
