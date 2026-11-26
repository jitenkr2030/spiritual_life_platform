from django.urls import path
from rest_framework.routers import DefaultRouter
from accounts.api import (
    LoyaltyAccountViewSet,
    MembershipViewSet,
    ReferralRewardViewSet,
    UserMembershipViewSet,
    login_view,
    logout_view,
    profile_view,
    register_view,
)
from assistant.api import AssistantConversationViewSet, assistant_chat
from community.api import (
    CommunityGroupViewSet,
    ContentReportViewSet,
    DirectMessageViewSet,
    FollowViewSet,
    LiveAudioRoomViewSet,
    PostViewSet,
    SpiritualChallengeViewSet,
    TravelGroupViewSet,
)
from core.api import (
    AuditLogViewSet,
    NotificationViewSet,
    PlatformSettingViewSet,
    SupportTicketViewSet,
    admin_bi_analytics,
)
from events.api import EventReviewViewSet, EventTicketViewSet, EventViewSet, SponsorshipViewSet, TicketTypeViewSet, VenueViewSet
from finance.api import CommissionRuleViewSet, CouponViewSet, PaymentViewSet, PayoutViewSet, RefundViewSet
from marketplace.api import (
    CartViewSet,
    DonationCampaignViewSet,
    DonationViewSet,
    OrderViewSet,
    ProductViewSet,
    SellerViewSet,
    WishlistViewSet,
)
from music.api import (
    AlbumViewSet,
    ArtistBookingViewSet,
    ArtistViewSet,
    ListeningHistoryViewSet,
    PlaylistViewSet,
    TrackViewSet,
)
from operations.api import (
    BoardingRecordViewSet,
    GPSLogViewSet,
    HotelCheckInViewSet,
    TripAssignmentViewSet,
    TripExpenseViewSet,
    TripIncidentViewSet,
    operations_dashboard,
)
from temples.api import (
    DarshanBookingRequestViewSet,
    TempleEventViewSet,
    TemplePartnerViewSet,
    TempleScheduleViewSet,
    TempleViewSet,
)
from tourism.api import (
    BookingViewSet,
    CustomItineraryViewSet,
    DepartureViewSet,
    DestinationViewSet,
    HotelViewSet,
    ItineraryViewSet,
    TourOperatorViewSet,
    TourPackageViewSet,
    TravelServiceBookingViewSet,
    TravelServiceListingViewSet,
    TripReviewViewSet,
    VehicleViewSet,
)

router = DefaultRouter()
# Tourism & Travel Marketplace
router.register("destinations", DestinationViewSet)
router.register("operators", TourOperatorViewSet)
router.register("tour-packages", TourPackageViewSet)
router.register("departures", DepartureViewSet)
router.register("vehicles", VehicleViewSet)
router.register("hotels", HotelViewSet)
router.register("bookings", BookingViewSet, basename="booking")
router.register("itineraries", ItineraryViewSet)
router.register("trip-reviews", TripReviewViewSet)
router.register("travel-services", TravelServiceListingViewSet)
router.register("travel-bookings", TravelServiceBookingViewSet, basename="travel-booking")
router.register("custom-itineraries", CustomItineraryViewSet, basename="custom-itinerary")

# Temples
router.register("temples", TempleViewSet)
router.register("temple-schedules", TempleScheduleViewSet)
router.register("temple-events", TempleEventViewSet)
router.register("temple-partners", TemplePartnerViewSet)
router.register("darshan-requests", DarshanBookingRequestViewSet, basename="darshan-request")

# Music & Artists
router.register("artists", ArtistViewSet)
router.register("albums", AlbumViewSet)
router.register("tracks", TrackViewSet)
router.register("playlists", PlaylistViewSet, basename="playlist")
router.register("listening-history", ListeningHistoryViewSet, basename="listening-history")
router.register("artist-bookings", ArtistBookingViewSet, basename="artist-booking")

# Events & Bhajan Clubbing
router.register("venues", VenueViewSet)
router.register("events", EventViewSet)
router.register("ticket-types", TicketTypeViewSet)
router.register("event-tickets", EventTicketViewSet, basename="event-ticket")
router.register("sponsorships", SponsorshipViewSet)
router.register("event-reviews", EventReviewViewSet)

# Community
router.register("community-groups", CommunityGroupViewSet)
router.register("posts", PostViewSet)
router.register("follows", FollowViewSet, basename="follow")
router.register("travel-groups", TravelGroupViewSet)
router.register("direct-messages", DirectMessageViewSet, basename="direct-message")
router.register("audio-rooms", LiveAudioRoomViewSet)
router.register("challenges", SpiritualChallengeViewSet)
router.register("content-reports", ContentReportViewSet, basename="content-report")

# Marketplace & Donations
router.register("sellers", SellerViewSet)
router.register("products", ProductViewSet)
router.register("cart", CartViewSet, basename="cart")
router.register("wishlist", WishlistViewSet, basename="wishlist")
router.register("orders", OrderViewSet, basename="order")
router.register("donation-campaigns", DonationCampaignViewSet)
router.register("donations", DonationViewSet, basename="donation")

# Operations
router.register("trip-assignments", TripAssignmentViewSet, basename="trip-assignment")
router.register("boarding-records", BoardingRecordViewSet)
router.register("gps-logs", GPSLogViewSet)
router.register("trip-incidents", TripIncidentViewSet)
router.register("trip-expenses", TripExpenseViewSet)
router.register("hotel-checkins", HotelCheckInViewSet)

# Finance
router.register("payments", PaymentViewSet, basename="payment")
router.register("refunds", RefundViewSet, basename="refund")
router.register("coupons", CouponViewSet)
router.register("commission-rules", CommissionRuleViewSet)
router.register("payouts", PayoutViewSet, basename="payout")

# Accounts, Loyalty & Memberships
router.register("memberships", MembershipViewSet)
router.register("user-memberships", UserMembershipViewSet, basename="user-membership")
router.register("loyalty", LoyaltyAccountViewSet, basename="loyalty")
router.register("referrals", ReferralRewardViewSet, basename="referral")

# Assistant & Core
router.register("assistant/conversations", AssistantConversationViewSet, basename="assistant-conversation")
router.register("support-tickets", SupportTicketViewSet, basename="support-ticket")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("platform-settings", PlatformSettingViewSet)
router.register("audit-logs", AuditLogViewSet)

urlpatterns = [
    path("auth/register/", register_view, name="api-register"),
    path("auth/login/", login_view, name="api-login"),
    path("auth/logout/", logout_view, name="api-logout"),
    path("auth/profile/", profile_view, name="api-profile"),
    path("operations/dashboard/", operations_dashboard, name="api-operations-dashboard"),
    path("assistant/chat/", assistant_chat, name="api-assistant-chat"),
    path("admin/analytics/", admin_bi_analytics, name="api-admin-analytics"),
] + router.urls
