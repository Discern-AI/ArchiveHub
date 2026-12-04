"""The directory and enquiries (SPEC §3.4, ADR-052).

Listings are drafts until their owner lists them. Searching nearby uses each listing's
coverage circle: a listing "covers" a place when the place is inside its radius.
Enquiries go through ArchiveHub, so no one's email address is shown; email notices say
only that there's a new message, with a link.
"""

from __future__ import annotations

import logging
import math
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from community.api import public_name
from community.models import Block, blocked_either_way, is_moderator
from core.models import audit

from .models import (
    OFFERS,
    Enquiry,
    EnquiryMessage,
    EnquiryStatus,
    Listing,
    ListingKind,
    ListingStatus,
)

router = Router()
logger = logging.getLogger(__name__)

MAX_LISTINGS = 5
MIN_SUMMARY = 30


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance (haversine)."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _homepage_link(owner) -> str | None:
    h = getattr(owner, "homepage", None)
    return f"/h/{h.slug}/" if h is not None and h.live else None


def listing_json(x: Listing, viewer=None, near: tuple[float, float] | None = None) -> dict:
    data: dict[str, Any] = {
        "id": str(x.id),
        "kind": x.kind,
        "kind_label": ListingKind(x.kind).label,
        "name": x.name,
        "summary": x.summary,
        "topics": x.topics,
        "period": x.period,
        "offers": [{"key": o, "label": OFFERS.get(o, o)} for o in x.offers],
        "fees": x.fees,
        "availability": x.availability,
        "area_name": x.area_name,
        "latitude": x.latitude,
        "longitude": x.longitude,
        "radius_km": x.radius_km,
        "accepts_enquiries": x.accepts_enquiries,
        "status": x.status,
        "hidden_reason": x.hidden_reason,
        "owner_name": public_name(x.owner),
        "owner_id": str(x.owner_id),
        "homepage": _homepage_link(x.owner),
        "mine": viewer is not None and x.owner_id == viewer.id,
        # Tips need a payment provider (ADR-053); until then the page says so.
        "tips_available": settings.PAYMENTS_PROVIDER != "none",
    }
    if near is not None:
        d = distance_km(near[0], near[1], x.latitude, x.longitude)
        data["distance_km"] = round(d, 1)
        data["covers"] = d <= x.radius_km
    return data


def check_listing(x: Listing) -> list[str]:
    """What has to be fixed before a listing can go in the directory."""
    problems = []
    if len(x.name.strip()) < 2:
        problems.append("Give the listing a name.")
    if len(x.summary.strip()) < MIN_SUMMARY:
        problems.append(f"Write a summary of at least {MIN_SUMMARY} characters.")
    if not x.area_name.strip():
        problems.append("Say which area you cover.")
    if not (-90 <= x.latitude <= 90 and -180 <= x.longitude <= 180):
        problems.append("Choose your area on the map.")
    if not x.offers:
        problems.append("Choose at least one thing you offer.")
    if "@" in x.summary or "@" in x.fees or "@" in x.availability:
        problems.append(
            "Leave out email addresses: people contact you through ArchiveHub, which keeps "
            "your address private."
        )
    return problems


# --- Browsing --------------------------------------------------------------------------


def find_listings(
    user, q: str = "", kind: str = "", offer: str = "",
    near: tuple[float, float] | None = None,
) -> list[dict[str, Any]]:  # fmt: skip
    """Live listings this person may see; covering a place first, then the nearest."""
    qs = Listing.objects.filter(status=ListingStatus.LIVE).select_related("owner__homepage")
    blocked = Block.objects.filter(Q(blocker=user) | Q(blocked=user))
    qs = qs.exclude(owner__in=blocked.values("blocked")).exclude(
        owner__in=blocked.values("blocker")
    )
    if kind:
        qs = qs.filter(kind=kind)
    for word in q.split()[:8]:
        qs = qs.filter(
            Q(name__icontains=word) | Q(summary__icontains=word) | Q(area_name__icontains=word)
            | Q(topics__icontains=word) | Q(period__icontains=word)
        )  # fmt: skip
    rows = [x for x in qs[:500] if not offer or offer in x.offers]
    out = [listing_json(x, user, near) for x in rows]
    if near:
        out.sort(key=lambda d: (not d["covers"], d["distance_km"]))
    return out


def locate(place: str) -> tuple[str, tuple[float, float]] | None:
    """A place name we can put on the map: our places, then c.1900 map names."""
    from connectors.live import _place_near

    place = place.strip()
    if not place:
        return None
    return _place_near([place] + [w.strip() for w in place.split(",") if w.strip()])


@router.get("/locate-place")
def locate_place(request: HttpRequest, q: str) -> dict[str, Any]:
    found = locate(q)
    if not found:
        raise HttpError(404, f"Couldn't find “{q.strip()}” on the map. Try a nearby town.")
    return {"name": found[0], "latitude": found[1][0], "longitude": found[1][1]}


@router.get("/directory")
def directory(
    request: HttpRequest,
    q: str = "",
    kind: str = "",
    offer: str = "",
    lat: float | None = None,
    lon: float | None = None,
    place: str = "",
) -> dict[str, Any]:
    near = (lat, lon) if lat is not None and lon is not None else None
    place_note = None
    if near is None and place.strip():
        found = locate(place)
        if found:
            near = found[1]
        else:
            place_note = (
                f"Couldn't find “{place.strip()}” on the map, so these aren't sorted by distance."
            )
    out = find_listings(request.user, q, kind, offer, near)
    return {
        "listings": out[:100],
        "place_note": place_note,
        "kinds": [{"key": k, "label": label} for k, label in ListingKind.choices],
        "offers": [{"key": k, "label": label} for k, label in OFFERS.items()],
        "searched": "Listings people have published in the ArchiveHub directory. It isn't "
        "every historian or service; ask local societies and record offices too.",
    }


@router.get("/directory/{listing_id}")
def get_listing(request: HttpRequest, listing_id: UUID) -> dict[str, Any]:
    x = get_object_or_404(Listing.objects.select_related("owner"), pk=listing_id)
    if (
        x.status != ListingStatus.LIVE
        and x.owner != request.user
        and not is_moderator(request.user)
    ):
        raise HttpError(404, "Not found.")
    if x.owner != request.user and blocked_either_way(x.owner, request.user):
        raise HttpError(404, "Not found.")
    return listing_json(x, request.user)


@router.get("/map/listings")
def map_listings(request: HttpRequest) -> dict[str, Any]:
    """Coverage areas for the map, as GeoJSON points with a radius to draw."""
    rows = Listing.objects.filter(status=ListingStatus.LIVE).select_related("owner")
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [x.longitude, x.latitude]},
                "properties": {
                    "id": str(x.id),
                    "name": x.name,
                    "kind": ListingKind(x.kind).label,
                    "area": x.area_name,
                    "radius_km": x.radius_km,
                    "link": f"/directory/{x.id}",
                },  # fmt: skip
            }
            for x in rows
            if not blocked_either_way(x.owner, request.user)
        ],
    }


# --- My listings -----------------------------------------------------------------------


class ListingIn(Schema):
    kind: str
    name: str
    summary: str = ""
    topics: list[str] = []
    period: str = ""
    offers: list[str] = []
    fees: str = ""
    availability: str = ""
    area_name: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    radius_km: int = 15
    accepts_enquiries: bool = True


def _apply(x: Listing, p: ListingIn) -> None:
    if p.kind not in ListingKind.values:
        raise HttpError(422, "Choose what kind of listing this is.")
    if not 1 <= p.radius_km <= 500:
        raise HttpError(
            422, "The area covered must be between 1 and 500 km across from its centre."
        )
    x.kind = p.kind
    x.name = p.name.strip()[:150]
    x.summary = p.summary.strip()[:2000]
    x.topics = [t.strip()[:40] for t in p.topics if t.strip()][:12]
    x.period = p.period.strip()[:100]
    x.offers = [o for o in dict.fromkeys(p.offers) if o in OFFERS]
    x.fees = p.fees.strip()[:300]
    x.availability = p.availability.strip()[:300]
    x.area_name = p.area_name.strip()[:150]
    x.latitude, x.longitude, x.radius_km = p.latitude, p.longitude, p.radius_km
    x.accepts_enquiries = p.accepts_enquiries


@router.get("/me/listings")
def my_listings(request: HttpRequest) -> list[dict[str, Any]]:
    rows = Listing.objects.filter(owner=request.user).select_related("owner")
    return [{**listing_json(x, request.user), "problems": check_listing(x)} for x in rows]


@router.post("/me/listings", response={201: dict})
def create_listing(request: HttpRequest, payload: ListingIn):
    if Listing.objects.filter(owner=request.user).count() >= MAX_LISTINGS:
        raise HttpError(422, f"You can have up to {MAX_LISTINGS} listings.")
    x = Listing(owner=request.user)
    _apply(x, payload)
    x.save()
    return Status(201, {**listing_json(x, request.user), "problems": check_listing(x)})


@router.put("/me/listings/{listing_id}")
def update_listing(request: HttpRequest, listing_id: UUID, payload: ListingIn) -> dict:
    x = get_object_or_404(Listing, pk=listing_id, owner=request.user)
    _apply(x, payload)
    if x.status == ListingStatus.LIVE and check_listing(x):
        x.status = ListingStatus.DRAFT  # an edit that breaks the check takes it out
    x.save()
    return {**listing_json(x, request.user), "problems": check_listing(x)}


@router.post("/me/listings/{listing_id}/publish")
def publish_listing(request: HttpRequest, listing_id: UUID) -> dict:
    x = get_object_or_404(Listing, pk=listing_id, owner=request.user)
    if x.status == ListingStatus.HIDDEN:
        raise HttpError(409, f"A moderator hid this listing. {x.hidden_reason} Edit it, "
                        "then it can be listed again.")  # fmt: skip
    problems = check_listing(x)
    if problems:
        raise HttpError(422, " ".join(problems))
    x.status = ListingStatus.LIVE
    x.save(update_fields=["status", "updated_at"])
    audit(request.user, "listing.publish", x)
    return {**listing_json(x, request.user), "problems": []}


@router.post("/me/listings/{listing_id}/unpublish")
def unpublish_listing(request: HttpRequest, listing_id: UUID) -> dict:
    x = get_object_or_404(Listing, pk=listing_id, owner=request.user)
    if x.status == ListingStatus.LIVE:
        x.status = ListingStatus.DRAFT
        x.save(update_fields=["status", "updated_at"])
    return {**listing_json(x, request.user), "problems": check_listing(x)}


@router.delete("/me/listings/{listing_id}", response={204: None})
def delete_listing(request: HttpRequest, listing_id: UUID):
    x = get_object_or_404(Listing, pk=listing_id, owner=request.user)
    audit(request.user, "listing.delete", x)
    x.delete()
    return Status(204, None)


# --- Enquiries -------------------------------------------------------------------------


class EnquiryIn(Schema):
    subject: str
    body: str


class MessageIn(Schema):
    body: str


def _notify(user, subject: str, link: str) -> None:
    """A short email with a link; never the message itself."""
    if not user.email:
        return
    try:
        send_mail(
            subject,
            f"{subject}\n\nRead and reply on ArchiveHub: {settings.SITE_URL}{link}\n\n"
            "You get this email because you're part of this conversation on ArchiveHub.",
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
        )
    except Exception:
        logger.exception("Couldn't send an enquiry notice")


def _enquiry_json(e: Enquiry, viewer, with_messages: bool = False) -> dict[str, Any]:
    owner_side = e.listing.owner_id == viewer.id
    other = e.sender if owner_side else e.listing.owner
    data = {
        "id": str(e.id),
        "subject": e.subject,
        "listing": {"id": str(e.listing_id), "name": e.listing.name},
        "with": public_name(other),
        "with_id": str(other.id),
        "role": "received" if owner_side else "sent",
        "status": e.status,
        "unread": e.unread_by_owner if owner_side else e.unread_by_sender,
        "last_message_at": e.last_message_at.isoformat(),
    }
    if with_messages:
        data["messages"] = [
            {
                "id": str(m.id),
                "author": public_name(m.author),
                "mine": m.author_id == viewer.id,
                "body": "" if m.hidden else m.body,
                "hidden": m.hidden,
                "created_at": m.created_at.isoformat(),
            }  # fmt: skip
            for m in e.messages.select_related("author")
        ]
        data["blocked"] = blocked_either_way(e.sender, e.listing.owner)
    return data


def _my_enquiries(user):
    return Enquiry.objects.filter(Q(sender=user) | Q(listing__owner=user)).select_related(
        "listing__owner", "sender"
    )


@router.post("/directory/{listing_id}/enquiries", response={201: dict})
def send_enquiry(request: HttpRequest, listing_id: UUID, payload: EnquiryIn):
    x = get_object_or_404(Listing.objects.select_related("owner"), pk=listing_id,
                          status=ListingStatus.LIVE)  # fmt: skip
    if x.owner == request.user:
        raise HttpError(422, "This is your own listing.")
    if not x.accepts_enquiries:
        raise HttpError(409, "This listing isn't taking enquiries at the moment.")
    if blocked_either_way(x.owner, request.user):
        raise HttpError(403, "You can't contact this listing.")
    since = timezone.now() - timedelta(days=1)
    if Enquiry.objects.filter(sender=request.user, created_at__gte=since).count() >= (
        settings.ENQUIRIES_PER_DAY
    ):
        raise HttpError(429, "That's the most new enquiries allowed in a day. Try tomorrow.")
    subject = " ".join(payload.subject.split())[:200]
    body = payload.body.strip()
    if not subject or not body:
        raise HttpError(422, "Write a subject and a message.")
    if len(body) > 5000:
        raise HttpError(422, "The message is too long (at most 5,000 characters).")
    now = timezone.now()
    e = Enquiry.objects.create(listing=x, sender=request.user, subject=subject,
                               last_message_at=now)  # fmt: skip
    EnquiryMessage.objects.create(enquiry=e, author=request.user, body=body)
    _notify(x.owner, f"New enquiry about {x.name}", f"/enquiries/{e.id}")
    return Status(201, _enquiry_json(e, request.user, with_messages=True))


@router.get("/enquiries")
def list_enquiries(request: HttpRequest) -> list[dict[str, Any]]:
    return [_enquiry_json(e, request.user) for e in _my_enquiries(request.user)[:200]]


@router.get("/enquiries/{enquiry_id}")
def get_enquiry(request: HttpRequest, enquiry_id: UUID) -> dict[str, Any]:
    e = get_object_or_404(_my_enquiries(request.user), pk=enquiry_id)
    field = "unread_by_owner" if e.listing.owner_id == request.user.id else "unread_by_sender"
    if getattr(e, field):
        setattr(e, field, False)
        e.save(update_fields=[field])
    return _enquiry_json(e, request.user, with_messages=True)


@router.post("/enquiries/{enquiry_id}/messages", response={201: dict})
def reply_enquiry(request: HttpRequest, enquiry_id: UUID, payload: MessageIn):
    e = get_object_or_404(_my_enquiries(request.user), pk=enquiry_id)
    if e.status == EnquiryStatus.CLOSED:
        raise HttpError(409, "This conversation is closed.")
    if blocked_either_way(e.sender, e.listing.owner):
        raise HttpError(403, "You can't send messages in this conversation.")
    body = payload.body.strip()
    if not body or len(body) > 5000:
        raise HttpError(422, "Write a message of up to 5,000 characters.")
    EnquiryMessage.objects.create(enquiry=e, author=request.user, body=body)
    owner_side = e.listing.owner_id == request.user.id
    e.last_message_at = timezone.now()
    e.unread_by_sender, e.unread_by_owner = owner_side, not owner_side
    e.save()
    other = e.sender if owner_side else e.listing.owner
    _notify(other, f"New reply: {e.subject}", f"/enquiries/{e.id}")
    return Status(201, _enquiry_json(e, request.user, with_messages=True))


@router.post("/enquiries/{enquiry_id}/close")
def close_enquiry(request: HttpRequest, enquiry_id: UUID) -> dict[str, Any]:
    e = get_object_or_404(_my_enquiries(request.user), pk=enquiry_id)
    e.status = EnquiryStatus.CLOSED
    e.save(update_fields=["status", "updated_at"])
    return _enquiry_json(e, request.user, with_messages=True)
