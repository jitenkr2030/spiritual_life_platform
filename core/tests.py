from datetime import date, timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import Membership, UserProfile
from community.models import Post, TravelGroup
from events.models import Event, TicketType
from marketplace.models import DonationCampaign, Product
from music.models import Artist, Track
from operations.models import TripAssignment
from temples.models import Temple
from tourism.models import Departure, TourPackage, TravelServiceListing, Vehicle

User = get_user_model()


class SpiritualPlatformEndToEndTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.get(username="admin_slp")
        self.operator_user = User.objects.get(username="operator_demo")

    def test_public_pages_and_portals(self):
        for path in ["/", "/tours/", "/temples/", "/music/", "/events/", "/community/", "/marketplace/"]:
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"Failed on {path}")

    def test_registration_referral_loyalty_and_membership(self):
        # Register referrer
        r1 = self.client.post(
            "/api/auth/register/",
            {"username": "devotee1", "password": "Password123!", "email": "d1@test.in", "city": "Delhi"},
            format="json",
        )
        self.assertEqual(r1.status_code, 201)
        ref_code = r1.data["referral_code"]
        self.client.post("/api/auth/logout/")

        # Register referred user
        r2 = self.client.post(
            "/api/auth/register/",
            {"username": "devotee2", "password": "Password123!", "referral_code": ref_code},
            format="json",
        )
        self.assertEqual(r2.status_code, 201)

        # Verify loyalty points credited to devotee1 (150 pts)
        d1 = User.objects.get(username="devotee1")
        self.assertEqual(d1.loyalty_account.points, 150)

        # Subscribe devotee2 to Devotee Plus membership
        mem = Membership.objects.get(plan_code="devotee_plus")
        sub_resp = self.client.post("/api/user-memberships/subscribe/", {"membership_id": mem.id}, format="json")
        self.assertEqual(sub_resp.status_code, 201)

        # Redeem loyalty points
        red_resp = self.client.post("/api/loyalty/redeem/", {"points": 50, "reason": "Test redeem"}, format="json")
        self.assertEqual(red_resp.status_code, 200)

    def test_tourism_search_seat_lock_booking_waitlist_and_cancel(self):
        # Filter packages
        res = self.client.get("/api/tour-packages/?departure_city=Delhi&max_budget=2500&temple=Vrindavan")
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(len(res.data["results"]), 1)

        dep = Departure.objects.first()
        u1 = User.objects.create_user("traveller1", password="Password123!")
        u2 = User.objects.create_user("traveller2", password="Password123!")

        self.client.force_authenticate(user=u1)
        # Lock seats S1, S2
        lk = self.client.post(f"/api/departures/{dep.id}/lock_seats/", {"seats": ["S1", "S2"]}, format="json")
        self.assertEqual(lk.status_code, 201)

        # Another user cannot lock S1
        self.client.force_authenticate(user=u2)
        lk_conflict = self.client.post(f"/api/departures/{dep.id}/lock_seats/", {"seats": ["S1"]}, format="json")
        self.assertEqual(lk_conflict.status_code, 409)

        # u1 books with coupon DARSHAN100
        self.client.force_authenticate(user=u1)
        bk = self.client.post(
            "/api/bookings/",
            {
                "departure": dep.id,
                "adult_count": 2,
                "selected_seats": ["S1", "S2"],
                "boarding_point": "Akshardham Metro Gate 1",
                "coupon_code": "DARSHAN100",
                "passenger_details": [{"name": "Asha"}, {"name": "Rohan"}],
                "advance_paid": "1000.00",
            },
            format="json",
        )
        self.assertEqual(bk.status_code, 201)
        booking_id = bk.data["id"]
        self.assertEqual(Decimal(bk.data["discount_amount"]), Decimal("100.00"))
        dep.refresh_from_db()
        self.assertEqual(dep.available_seats, 38)

        # Boarding pass & invoice
        self.assertEqual(self.client.get(f"/api/bookings/{booking_id}/boarding_pass/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/bookings/{booking_id}/invoice/").status_code, 200)

        # Waitlist test: u2 requests 39 seats (> 38 available)
        self.client.force_authenticate(user=u2)
        bk2 = self.client.post(
            "/api/bookings/",
            {"departure": dep.id, "adult_count": 39, "passenger_details": [{"name": "Group"}]},
            format="json",
        )
        self.assertEqual(bk2.status_code, 201)
        self.assertEqual(bk2.data["status"], "waitlisted")

        # Cancel u1 booking -> restores 2 seats (40 available) & promotes u2!
        self.client.force_authenticate(user=u1)
        cancel_res = self.client.post(f"/api/bookings/{booking_id}/cancel/", {"reason": "Plans changed"}, format="json")
        self.assertEqual(cancel_res.status_code, 200)
        self.assertEqual(cancel_res.data["status"], "cancelled")

        self.client.force_authenticate(user=u2)
        bk2_after = self.client.get(f"/api/bookings/{bk2.data['id']}/")
        self.assertEqual(bk2_after.data["status"], "pending")

        # Travel service booking & custom itinerary
        listing = TravelServiceListing.objects.first()
        ts_res = self.client.post(
            "/api/travel-bookings/",
            {"listing": listing.id, "travel_date": str(date.today() + timedelta(days=3)), "quantity": 2},
            format="json",
        )
        self.assertEqual(ts_res.status_code, 201)

        ci_res = self.client.post(
            "/api/custom-itineraries/",
            {
                "title": "My Braj Circuit",
                "origin_city": "Delhi",
                "cities": ["Mathura", "Vrindavan"],
                "start_date": str(date.today() + timedelta(days=5)),
                "end_date": str(date.today() + timedelta(days=7)),
                "budget": "5000.00",
            },
            format="json",
        )
        self.assertEqual(ci_res.status_code, 201)
        self.assertEqual(len(ci_res.data["plan_details"]["days"]), 2)

    def test_temples_and_darshan_request(self):
        temple = Temple.objects.first()
        self.assertEqual(self.client.get(f"/api/temples/{temple.id}/live_darshan/").status_code, 200)
        u = User.objects.create_user("pilgrim", password="Password123!")
        self.client.force_authenticate(user=u)
        dr = self.client.post(
            "/api/darshan-requests/",
            {"temple": temple.id, "service_type": "darshan_assistance", "preferred_date": str(date.today() + timedelta(days=4)), "visitor_count": 3},
            format="json",
        )
        self.assertEqual(dr.status_code, 201)
        self.assertIn("Planned darshan assistance", dr.data["disclaimer"])

    def test_music_streaming_playlists_and_artist_booking(self):
        u = User.objects.create_user("listener", password="Password123!")
        self.client.force_authenticate(user=u)
        track = Track.objects.first()
        play_res = self.client.post(f"/api/tracks/{track.id}/play/", {}, format="json")
        self.assertEqual(play_res.status_code, 200)
        self.assertEqual(play_res.data["play_count"], 1)
        self.assertEqual(self.client.post(f"/api/tracks/{track.id}/favorite/", {}, format="json").data["favorited"], True)
        self.assertEqual(self.client.get(f"/api/tracks/{track.id}/lyrics/").status_code, 200)

        pl = self.client.post("/api/playlists/", {"title": "Evening Kirtan"}, format="json")
        self.assertEqual(pl.status_code, 201)
        self.assertEqual(self.client.post(f"/api/playlists/{pl.data['id']}/add_track/", {"track_id": track.id}, format="json").status_code, 200)

        artist = Artist.objects.first()
        ab = self.client.post(
            "/api/artist-bookings/",
            {"artist": artist.id, "event_title": "Satsang Night", "event_date": str(timezone.now() + timedelta(days=10)), "location": "Noida"},
            format="json",
        )
        self.assertEqual(ab.status_code, 201)

    def test_events_ticketing_qr_checkin_and_reports(self):
        u = User.objects.create_user("clubber", password="Password123!")
        self.client.force_authenticate(user=u)
        ev = Event.objects.first()
        tt = TicketType.objects.filter(event=ev).first()
        tk = self.client.post("/api/event-tickets/", {"ticket_type": tt.id, "quantity": 2}, format="json")
        self.assertEqual(tk.status_code, 201)
        code = tk.data["ticket_code"]

        # Organizer / admin checks in QR ticket
        self.client.force_authenticate(user=self.admin)
        ci = self.client.post("/api/event-tickets/check_in/", {"ticket_code": code}, format="json")
        self.assertEqual(ci.status_code, 200)
        self.assertEqual(ci.data["status"], "checked_in")
        # Duplicate check-in prevented
        ci2 = self.client.post("/api/event-tickets/check_in/", {"ticket_code": code}, format="json")
        self.assertEqual(ci2.status_code, 400)
        # Reports
        self.assertEqual(self.client.get(f"/api/events/{ev.id}/attendees/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/events/{ev.id}/revenue/").status_code, 200)

    def test_community_and_yatra_groups(self):
        u = User.objects.create_user("devotee_social", password="Password123!")
        self.client.force_authenticate(user=u)
        post = Post.objects.first()
        r = self.client.post(f"/api/posts/{post.id}/react/", {"reaction_type": "pranam"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["likes_count"], 1)

        tg = TravelGroup.objects.first()
        j = self.client.post(f"/api/travel-groups/{tg.id}/join/", {}, format="json")
        self.assertEqual(j.status_code, 200)
        m = self.client.post(f"/api/travel-groups/{tg.id}/messages/", {"body": "Pick up at Kashmere Gate?"}, format="json")
        self.assertEqual(m.status_code, 201)

    def test_marketplace_cart_checkout_and_donations(self):
        u = User.objects.create_user("shopper", password="Password123!")
        self.client.force_authenticate(user=u)
        prod = Product.objects.first()
        initial_stock = prod.stock
        self.assertEqual(self.client.post("/api/cart/", {"product": prod.id, "quantity": 2}, format="json").status_code, 201)
        chk = self.client.post("/api/cart/checkout/", {"shipping_address": "Sector 18, Noida"}, format="json")
        self.assertEqual(chk.status_code, 201)
        prod.refresh_from_db()
        self.assertEqual(prod.stock, initial_stock - 2)

        camp = DonationCampaign.objects.first()
        don = self.client.post("/api/donations/", {"campaign": camp.id, "amount": "501.00"}, format="json")
        self.assertEqual(don.status_code, 201)
        self.assertEqual(self.client.get(f"/api/donations/{don.data['id']}/receipt/").status_code, 200)

    def test_operations_finance_ai_and_admin_bi(self):
        # Setup booking & assignment
        u = User.objects.create_user("yatri", password="Password123!")
        driver = User.objects.create_user("driver1", password="Password123!")
        UserProfile.objects.create(user=driver, role="driver")
        dep = Departure.objects.first()
        vehicle = Vehicle.objects.first()
        assignment = TripAssignment.objects.create(
            departure=dep, vehicle=vehicle, driver=driver, tour_manager=self.operator_user
        )

        self.client.force_authenticate(user=u)
        bk = self.client.post(
            "/api/bookings/",
            {"departure": dep.id, "adult_count": 1, "passenger_details": [{"name": "Yatri One"}]},
            format="json",
        ).data

        # Payment create_order & verify
        pay = self.client.post(
            "/api/payments/create_order/",
            {"purpose": "tour_booking", "reference": bk["booking_reference"], "amount": bk["amount"]},
            format="json",
        )
        self.assertEqual(pay.status_code, 201)
        ver = self.client.post(
            f"/api/payments/{pay.data['id']}/verify/",
            {"provider_payment_id": "pay_sim_12345"},
            format="json",
        )
        self.assertEqual(ver.status_code, 200)
        self.assertEqual(ver.data["status"], "success")

        # Driver / Operator operations
        self.client.force_authenticate(user=driver)
        self.assertEqual(self.client.get("/api/operations/dashboard/").status_code, 200)
        self.assertEqual(self.client.post(f"/api/trip-assignments/{assignment.id}/start_trip/", {}, format="json").status_code, 200)
        scan = self.client.post("/api/boarding-records/scan_qr/", {"booking_reference": bk["booking_reference"]}, format="json")
        self.assertEqual(scan.status_code, 200)
        gps = self.client.post(
            "/api/gps-logs/",
            {"departure": dep.id, "latitude": "27.5706", "longitude": "77.6900", "speed_kmph": "62.5", "recorded_at": timezone.now().isoformat()},
            format="json",
        )
        self.assertEqual(gps.status_code, 201)
        self.assertEqual(self.client.get(f"/api/gps-logs/latest/?departure={dep.id}").status_code, 200)

        # AI Assistant Yatra & Budget Planner
        self.client.force_authenticate(user=u)
        ai = self.client.post(
            "/api/assistant/chat/",
            {"prompt": "I live in Delhi and want to visit three Krishna temples this weekend with my family. My budget is ₹3,000 per person."},
            format="json",
        )
        self.assertEqual(ai.status_code, 201)
        self.assertGreaterEqual(len(ai.data["packages"]), 1)
        self.assertGreaterEqual(len(ai.data["citations"]), 1)

        # Admin BI & Settlements
        self.client.force_authenticate(user=self.admin)
        bi = self.client.get("/api/admin/analytics/")
        self.assertEqual(bi.status_code, 200)
        self.assertIn("tourism", bi.data)
        stl = self.client.post("/api/payouts/generate_settlements/", {"period_label": "2026-11"}, format="json")
        self.assertEqual(stl.status_code, 200)
        self.assertGreaterEqual(stl.data["generated"], 1)
