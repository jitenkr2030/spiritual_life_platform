from django.urls import path, include
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
@api_view(["GET"])
@permission_classes([AllowAny])
def status(request):
    return Response({"name":"Spiritual Life Platform","status":"running","api_version":"v1"})
urlpatterns = [path("status/", status), path("", include("config.api_urls"))]
