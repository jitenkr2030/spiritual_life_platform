from datetime import date, datetime, time, timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import Membership
from accounts.services import ensure_user_account_records
from community.models import CommunityGroup, LiveAudioRoom, Post, SpiritualChallenge, TravelGroup
from events.models import Event, TicketType, Venue
from finance.models import CommissionRule, Coupon
from marketplace.models import DonationCampaign, Product, Seller
from music.models import Album, Artist, Playlist, Track
from temples.models import Temple, TempleEvent, TemplePartner, TempleSchedule
from tourism.models import (
    Departure,
    Destination,
    Hotel,
    Itinerary,
    PackageStop,
    TourOperator,
    TourPackage,
    TravelServiceListing,
    Vehicle,
)

User = get_user_model()


class Command(BaseCommand):
    help = "Seed Spiritual Life Platform with realistic sample data across all modules."

    def handle(self, *args, **options):
        admin_user, _ = User.objects.get_or_create(
            username="admin_slp", defaults={"email": "admin@spirituallife.in", "is_staff": True, "is_superuser": True}
        )
        admin_user.set_password("SpiritualAdmin123!")
        admin_user.save()
        ensure_user_account_records(admin_user, role="admin")

        op_user, _ = User.objects.get_or_create(username="operator_demo", defaults={"email": "operator@spirituallife.in"})
        op_user.set_password("Operator123!")
        op_user.save()
        ensure_user_account_records(op_user, role="operator")

        operator, _ = TourOperator.objects.get_or_create(
            name="WeekendDarshan Travels",
            defaults={
                "owner": op_user,
                "phone": "+91-9811000001",
                "email": "ops@weekenddarshan.in",
                "verified": True,
                "b2b_enabled": True,
            },
        )

        # Destinations
        dest_specs = [
            ("Khatu Shyam Ji", "Rajasthan", True),
            ("Salasar Balaji", "Rajasthan", True),
            ("Vrindavan", "Uttar Pradesh", True),
            ("Mathura", "Uttar Pradesh", True),
            ("Haridwar", "Uttarakhand", True),
            ("Rishikesh", "Uttarakhand", True),
            ("Ayodhya", "Uttar Pradesh", True),
            ("Varanasi", "Uttar Pradesh", True),
            ("Katra (Vaishno Devi)", "Jammu & Kashmir", True),
            ("Kedarnath", "Uttarakhand", False),
        ]
        dests = {}
        for name, state, trending in dest_specs:
            d, _ = Destination.objects.get_or_create(
                name=name, defaults={"state": state, "featured": trending, "is_trending": trending}
            )
            dests[name] = d

        # Vehicles & Hotels
        Vehicle.objects.get_or_create(
            registration_number="DL01PC9001",
            defaults={"operator": operator, "vehicle_type": "AC Volvo 2x2 Semi-Sleeper", "seat_capacity": 40, "verified": True},
        )
        Hotel.objects.get_or_create(
            name="Braj Dham Resort",
            destination=dests["Vrindavan"],
            defaults={"category": "deluxe", "price_per_night": Decimal("1800"), "verified": True},
        )

        # Tour Packages & Departures
        pkg_specs = [
            ("Rajasthan Premium Combo: Khatu Shyam Ji + Salasar Balaji", "rajasthan-premium-combo", "weekend", "Delhi", 38, Decimal("2499"), "Krishna / Shyam", ["Khatu Shyam Ji", "Salasar Balaji"]),
            ("Braj Yatra Special: Mathura + Vrindavan + Govardhan", "braj-yatra-special", "weekend", "Delhi", 36, Decimal("2199"), "Krishna", ["Mathura", "Vrindavan"]),
            ("Ganga Yatra: Haridwar + Rishikesh + Neelkanth", "ganga-yatra", "weekend", "Delhi", 38, Decimal("2399"), "Shiv", ["Haridwar", "Rishikesh"]),
            ("Ayodhya Dham Yatra: Ram Mandir + Hanuman Garhi", "ayodhya-dham-yatra", "pilgrimage", "Delhi", 60, Decimal("4999"), "Ram", ["Ayodhya"]),
            ("Vaishno Devi Express Yatra", "vaishno-devi-express", "pilgrimage", "Delhi", 64, Decimal("5499"), "Mata Rani", ["Katra (Vaishno Devi)"]),
            ("Kashi Vishwanath & Ganga Aarti Yatra", "kashi-vishwanath-yatra", "jyotirlinga", "Delhi", 72, Decimal("5999"), "Shiv", ["Varanasi"]),
        ]
        next_sat = timezone.now() + timedelta(days=(5 - timezone.now().weekday()) % 7 or 7)
        sat_night = next_sat.replace(hour=21, minute=30, second=0, microsecond=0)

        for title, slug, cat, city, dur, price, interest, stop_names in pkg_specs:
            pkg, created = TourPackage.objects.get_or_create(
                slug=slug,
                defaults={
                    "operator": operator,
                    "title": title,
                    "category": cat,
                    "description": f"Curated {cat} spiritual journey departing Saturday night from {city} with planned darshan assistance and Monday morning return.",
                    "departure_city": city,
                    "duration_hours": dur,
                    "base_price": price,
                    "child_price": (price * Decimal("0.75")).quantize(Decimal("1")),
                    "spiritual_interest": interest,
                    "featured": True,
                    "inclusions": "AC Volvo bus, Satvik meals, Tour Manager, Travel insurance, Planned darshan assistance",
                },
            )
            if created:
                for idx, sname in enumerate(stop_names, start=1):
                    PackageStop.objects.create(package=pkg, destination=dests[sname], sequence=idx, planned_hours=4)
                Itinerary.objects.create(package=pkg, day_number=1, title="Saturday Night Departure", details="Board from Akshardham / Majnu Ka Tila.")
                Itinerary.objects.create(package=pkg, day_number=2, title="Sunday Temple Darshan & Aarti", details="Planned darshan assistance and evening satsang.")
                Departure.objects.create(
                    package=pkg,
                    departure_at=sat_night,
                    return_at=sat_night + timedelta(hours=dur),
                    boarding_points=["Akshardham Metro Gate 1", "Kashmere Gate", "Dhaula Kuan"],
                    total_seats=40,
                    available_seats=40,
                    coordinator_name="Raghav Sharma",
                    coordinator_phone="+91-9811000099",
                )

        # Travel Marketplace Services
        TravelServiceListing.objects.get_or_create(
            title="Delhi to Katra Volvo Sleeper",
            defaults={"service_type": "bus", "provider_name": "Spiritual Express", "origin": "Delhi", "destination": "Katra", "price": Decimal("1299")},
        )
        TravelServiceListing.objects.get_or_create(
            title="Kedarnath Helicopter Shuttle",
            defaults={"service_type": "helicopter", "provider_name": "Himalayan Heli Seva", "origin": "Phata", "destination": "Kedarnath", "price": Decimal("7500")},
        )

        # Temples
        temple_specs = [
            ("Banke Bihari Temple", "Lord Krishna", "Vrindavan", "Uttar Pradesh"),
            ("Khatu Shyam Ji Temple", "Barbarika / Khatu Shyam", "Sikar", "Rajasthan"),
            ("Shri Ram Janmabhoomi Mandir", "Lord Ram", "Ayodhya", "Uttar Pradesh"),
            ("Kashi Vishwanath Temple", "Lord Shiva", "Varanasi", "Uttar Pradesh"),
        ]
        for tname, deity, tcity, tstate in temple_specs:
            t, tcreated = Temple.objects.get_or_create(
                name=tname,
                defaults={
                    "deity": deity,
                    "city": tcity,
                    "state": tstate,
                    "opening_hours": "05:00 AM - 12:30 PM, 04:00 PM - 09:30 PM",
                    "description": f"Sacred {deity} temple in {tcity}, {tstate}.",
                    "verified": True,
                },
            )
            if tcreated:
                TempleSchedule.objects.create(
                    temple=t, schedule_type="aarti", title="Mangala Aarti", start_time=time(5, 30), end_time=time(6, 15)
                )
                TempleEvent.objects.create(temple=t, title="Ekadashi Special Kirtan", starts_at=sat_night + timedelta(days=3))
                TemplePartner.objects.get_or_create(
                    temple=t, defaults={"user": admin_user, "contact_name": "Temple Office", "contact_email": "seva@temple.org", "verified": True}
                )

        # Music & Artists
        artist, _ = Artist.objects.get_or_create(
            stage_name="DJ Bhakti & Kirtan Collective",
            defaults={"owner": admin_user, "artist_type": "dj", "is_dj": True, "languages": "Hindi, Sanskrit", "verified": True, "booking_fee": Decimal("25000")},
        )
        album, _ = Album.objects.get_or_create(title="Vrindavan EDM Kirtan", artist=artist, defaults={"licensed": True})
        tr1, _ = Track.objects.get_or_create(
            title="Radhe Radhe Govinda (EDM Kirtan)",
            artist=artist,
            defaults={"album": album, "category": "edm_kirtan", "deity": "Krishna", "language": "Hindi", "lyrics": "Radhe Radhe Govinda, Jai Radhe Radhe...", "approved": True, "duration_seconds": 245},
        )
        tr2, _ = Track.objects.get_or_create(
            title="Har Har Shambhu Meditation Mix",
            artist=artist,
            defaults={"album": album, "category": "dj_remix", "deity": "Shiv", "language": "Sanskrit", "lyrics": "Om Namah Shivaya...", "approved": True, "duration_seconds": 290},
        )
        pl, _ = Playlist.objects.get_or_create(user=admin_user, title="Morning Bhakti & Aarti", defaults={"is_public": True})
        pl.tracks.add(tr1, tr2)

        # Events & Bhajan Clubbing
        venue, _ = Venue.objects.get_or_create(
            name="Siri Fort Spiritual Arena", defaults={"address": "August Kranti Marg", "city": "Delhi", "capacity": 1200, "verified": True}
        )
        ev, ev_created = Event.objects.get_or_create(
            title="Krishna DJ Night & Maha Kirtan",
            defaults={
                "organizer": admin_user,
                "category": "krishna_dj_night",
                "description": "High-energy devotional DJ bhajan clubbing night with live mridanga & bansuri.",
                "venue": venue,
                "starts_at": sat_night + timedelta(days=5),
                "ends_at": sat_night + timedelta(days=5, hours=4),
                "published": True,
                "featured": True,
            },
        )
        if ev_created:
            ev.artists.add(artist)
            TicketType.objects.create(event=ev, name="General Pass", tier="general", price=Decimal("499"), capacity=500)
            TicketType.objects.create(event=ev, name="VIP Kirtan Lounge", tier="vip", price=Decimal("1499"), capacity=100)

        # Community & Yatra Groups
        CommunityGroup.objects.get_or_create(name="Delhi NCR Krishna Bhakts", defaults={"city": "Delhi", "created_by": admin_user})
        TravelGroup.objects.get_or_create(
            title="Delhi to Vrindavan Weekend Carpool & Bus",
            defaults={"origin_city": "Delhi", "destination": "Vrindavan", "travel_date": date.today() + timedelta(days=6), "verified_trip": True, "created_by": admin_user, "coordinator": admin_user},
        )
        Post.objects.get_or_create(
            author=admin_user,
            text="Attended Mangala Aarti at Banke Bihari Ji today! Hare Krishna.",
            defaults={"post_type": "temple_checkin", "location": "Vrindavan"},
        )
        LiveAudioRoom.objects.get_or_create(title="Evening Gita Chanting Circle", defaults={"host": admin_user, "topic": "Bhagavad Gita Chapter 12"})
        SpiritualChallenge.objects.get_or_create(
            title="21-Day Morning Hanuman Chalisa Challenge", defaults={"description": "Listen or chant daily for 21 days.", "target_days": 21, "reward_points": 210}
        )

        # Marketplace & Donations
        seller, _ = Seller.objects.get_or_create(user=admin_user, defaults={"store_name": "Kashi Sacred Essentials", "verified": True})
        Product.objects.get_or_create(
            seller=seller,
            name="Original Tulsi Kanthi Mala",
            defaults={"category": "malas", "price": Decimal("299"), "stock": 100, "description": "Handcrafted Vrindavan Tulsi mala."},
        )
        Product.objects.get_or_create(
            seller=seller,
            name="Mathura Peda Prasad Box",
            defaults={"category": "prasad", "price": Decimal("399"), "stock": 50, "is_prasad": True},
        )
        DonationCampaign.objects.get_or_create(
            title="Vrindavan Gau Seva & Annadan",
            defaults={"organization": "Braj Seva Trust", "category": "gau_seva", "target_amount": Decimal("500000"), "verified": True},
        )

        # Memberships, Coupons, Commission Rules
        Membership.objects.get_or_create(
            plan_code="devotee_plus",
            defaults={"name": "Devotee Plus", "price": Decimal("999"), "duration_days": 365, "discount_percent": Decimal("5"), "benefits": "5% discount on tours & priority support"},
        )
        Membership.objects.get_or_create(
            plan_code="premium_traveller",
            defaults={"name": "Premium Traveller", "price": Decimal("2499"), "duration_days": 365, "discount_percent": Decimal("10"), "benefits": "10% discount on tours, ad-free bhajans & VIP event access"},
        )
        Coupon.objects.get_or_create(
            code="DARSHAN100",
            defaults={
                "discount_type": "flat",
                "discount_value": Decimal("100"),
                "valid_from": timezone.now() - timedelta(days=1),
                "valid_until": timezone.now() + timedelta(days=180),
                "max_uses": 1000,
            },
        )
        CommissionRule.objects.get_or_create(name="Standard Tourism Commission", defaults={"vertical": "tourism", "percentage": Decimal("10")})

        self.stdout.write(self.style.SUCCESS("Seeded Spiritual Life Platform successfully!"))
