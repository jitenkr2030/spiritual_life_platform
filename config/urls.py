from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from core.views import (
    assistant_portal,
    community_portal,
    dashboard,
    events_portal,
    home,
    marketplace_portal,
    music_portal,
    temples_portal,
    tours_portal,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", home, name="home"),
    path("tours/", tours_portal, name="tours"),
    path("temples/", temples_portal, name="temples"),
    path("music/", music_portal, name="music"),
    path("events/", events_portal, name="events"),
    path("community/", community_portal, name="community"),
    path("marketplace/", marketplace_portal, name="marketplace"),
    path("assistant/", assistant_portal, name="assistant"),
    path("dashboard/", dashboard, name="dashboard"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("api/", include("core.api_urls")),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
