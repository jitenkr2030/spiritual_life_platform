from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.apps import apps
def home(request):
    return render(request, "home.html")
@login_required
def dashboard(request):
    counts = {}
    for model_name, label in [
        ("tourism.TourPackage","Tour packages"), ("tourism.Booking","Bookings"),
        ("temples.Temple","Temples"), ("music.Track","Music tracks"),
        ("events.Event","Events"), ("marketplace.Product","Products"),
    ]:
        try: counts[label] = apps.get_model(model_name).objects.count()
        except Exception: counts[label] = 0
    return render(request, "dashboard.html", {"counts": counts})
