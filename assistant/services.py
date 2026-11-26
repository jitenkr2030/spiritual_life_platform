import os
import re
from decimal import Decimal
import requests
from django.db.models import Q
from assistant.models import AssistantConversation, AssistantMessage, AIRecommendationLog
from tourism.models import TourPackage, Departure
from temples.models import Temple
from music.models import Track
from events.models import Event


DEITY_KEYWORDS = ["krishna", "shiv", "shiva", "ram", "hanuman", "mata", "devi", "ganesh", "sai", "vishnu", "radha"]
CITY_KEYWORDS = [
    "delhi",
    "vrindavan",
    "mathura",
    "govardhan",
    "khatu",
    "salasar",
    "haridwar",
    "rishikesh",
    "ayodhya",
    "varanasi",
    "kashi",
    "vaishno devi",
    "katra",
    "tirupati",
    "kedarnath",
    "badrinath",
]


def _extract_budget(text: str):
    match = re.search(r"(?:rs\.?|inr|₹|budget\s*(?:of|is)?)\s*([0-9][0-9,]{2,6})", text, flags=re.IGNORECASE)
    if match:
        return Decimal(match.group(1).replace(",", ""))
    return None


def _call_openai_optional(prompt: str, context_summary: str) -> str | None:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": "gpt-4o-mini",
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are the Spiritual Life Platform AI Assistant. Use only the verified platform catalog "
                            "provided below. Always refer to temple darshan as planned darshan assistance rather than "
                            "guaranteed entry.\n\nPlatform Catalog:\n" + context_summary
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.4,
            },
            timeout=15,
        )
        if resp.ok:
            return resp.json()["choices"][0]["message"]["content"]
    except Exception:
        return None
    return None


def generate_spiritual_assistant_reply(user, prompt: str, conversation=None):
    lower = prompt.lower()
    budget = _extract_budget(prompt)
    matched_deities = [d for d in DEITY_KEYWORDS if d in lower]
    matched_cities = [c for c in CITY_KEYWORDS if c in lower]

    pkg_qs = TourPackage.objects.filter(active=True).select_related("operator")
    if "weekend" in lower:
        pkg_qs = pkg_qs.filter(category="weekend")
    if budget:
        pkg_qs = pkg_qs.filter(base_price__lte=budget)
    if matched_cities:
        city_q = Q()
        for c in matched_cities:
            city_q |= Q(title__icontains=c) | Q(departure_city__icontains=c) | Q(description__icontains=c) | Q(destinations__name__icontains=c)
        pkg_qs = pkg_qs.filter(city_q).distinct()
    if matched_deities:
        deity_q = Q()
        for d in matched_deities:
            deity_q |= Q(title__icontains=d) | Q(description__icontains=d) | Q(spiritual_interest__icontains=d)
        pkg_qs = pkg_qs.filter(deity_q).distinct()
    packages = list(pkg_qs[:5])
    if not packages:
        packages = list(TourPackage.objects.filter(active=True)[:3])

    temple_qs = Temple.objects.filter(verified=True)
    if matched_cities or matched_deities:
        tq = Q()
        for c in matched_cities:
            tq |= Q(city__icontains=c) | Q(state__icontains=c) | Q(name__icontains=c)
        for d in matched_deities:
            tq |= Q(deity__icontains=d) | Q(name__icontains=d)
        temple_qs = temple_qs.filter(tq)
    temples = list(temple_qs[:5])

    track_qs = Track.objects.filter(approved=True)
    if matched_deities:
        mq = Q()
        for d in matched_deities:
            mq |= Q(deity__icontains=d) | Q(title__icontains=d) | Q(category__icontains=d)
        track_qs = track_qs.filter(mq)
    tracks = list(track_qs[:5])

    event_qs = Event.objects.filter(published=True)
    if matched_deities or matched_cities:
        eq = Q()
        for d in matched_deities:
            eq |= Q(title__icontains=d) | Q(description__icontains=d)
        for c in matched_cities:
            eq |= Q(venue__city__icontains=c)
        event_qs = event_qs.filter(eq)
    events = list(event_qs[:3])

    citations = []
    lines = ["Here is your personalized Spiritual Life plan based on available platform offerings:\n"]

    if temples:
        lines.append("**Recommended Temples:**")
        for t in temples:
            lines.append(f"- {t.name} ({t.city}, {t.state}) — Deity: {t.deity or 'Sacred Shrine'}, Hours: {t.opening_hours or 'Check schedule'}")
            citations.append({"type": "temple", "id": t.id, "name": t.name})

    if packages:
        lines.append("\n**Matching Tour Packages & Departures:**")
        for p in packages:
            next_dep = Departure.objects.filter(package=p, status="scheduled").order_by("departure_at").first()
            dep_info = (
                f"Next departure: {next_dep.departure_at:%d %b %Y %H:%M} ({next_dep.available_seats} seats left)"
                if next_dep
                else "Check upcoming departures"
            )
            lines.append(
                f"- {p.title} | From {p.departure_city} | ₹{p.base_price}/person | {p.bus_type} | {dep_info} | Book: /api/tour-packages/{p.id}/"
            )
            citations.append({"type": "tour_package", "id": p.id, "title": p.title, "price": str(p.base_price)})

    if events:
        lines.append("\n**Upcoming Bhajan & Devotional Events:**")
        for ev in events:
            lines.append(f"- {ev.title} at {ev.venue.name}, {ev.venue.city} ({ev.starts_at:%d %b %Y})")
            citations.append({"type": "event", "id": ev.id, "title": ev.title})

    if tracks:
        lines.append("\n**Devotional Bhajans & Kirtan:**")
        for tr in tracks:
            lines.append(f"- {tr.title} by {tr.artist.stage_name} ({tr.category}, {tr.language})")
            citations.append({"type": "track", "id": tr.id, "title": tr.title})

    lines.append(
        "\n*Note: Tour packages include planned darshan assistance and queue coordination; final temple entry and waiting times depend on temple trust regulations.*"
    )

    fallback_reply = "\n".join(lines)
    ai_reply = _call_openai_optional(prompt, fallback_reply) or fallback_reply

    if conversation is None:
        conversation = AssistantConversation.objects.create(user=user, title=prompt[:120])
    AssistantMessage.objects.create(conversation=conversation, role="user", content=prompt)
    assistant_msg = AssistantMessage.objects.create(
        conversation=conversation, role="assistant", content=ai_reply, citations=citations
    )
    AIRecommendationLog.objects.create(
        user=user,
        recommendation_type="yatra_and_discovery",
        input_summary=prompt[:500],
        output_summary=ai_reply[:500],
    )
    return {
        "conversation_id": conversation.id,
        "message_id": assistant_msg.id,
        "reply": ai_reply,
        "citations": citations,
        "packages": [{"id": p.id, "title": p.title, "price": str(p.base_price)} for p in packages],
        "temples": [{"id": t.id, "name": t.name, "city": t.city} for t in temples],
        "tracks": [{"id": tr.id, "title": tr.title} for tr in tracks],
        "events": [{"id": ev.id, "title": ev.title} for ev in events],
    }
