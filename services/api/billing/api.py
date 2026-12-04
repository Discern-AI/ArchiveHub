"""Credits: balance and history. Buying credits waits for a payment provider (ADR-053)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.http import HttpRequest
from ninja import Router
from ninja.errors import HttpError

from .models import EntryKind, LedgerEntry, balance

router = Router()

NOT_SET_UP = (
    "Buying credits isn't switched on yet: ArchiveHub hasn't set up a payment provider. "
    "Nothing has been charged."
)


@router.get("/credits")
def credits(request: HttpRequest) -> dict[str, Any]:
    entries = LedgerEntry.objects.filter(user=request.user)[:100]
    return {
        "balance": balance(request.user),
        "charging": settings.CREDITS_CHARGING,
        "can_buy": settings.PAYMENTS_PROVIDER != "none",
        "note": (
            "Jobs that use credits take them when you confirm the estimate, and give them back "
            "if the job fails."
            if settings.CREDITS_CHARGING
            else "Credits aren't being charged yet. Jobs show an estimate and record what they "
            "would use, so you can see costs before charging starts."
        ),
        "entries": [
            {
                "at": e.created_at.isoformat(),
                "kind": e.kind,
                "kind_label": EntryKind(e.kind).label,
                "credits": e.credits,
                "reason": e.reason,
            }  # fmt: skip
            for e in entries
        ],
    }


@router.post("/credits/purchase")
def purchase(request: HttpRequest) -> dict[str, Any]:
    if settings.PAYMENTS_PROVIDER == "none":
        raise HttpError(503, NOT_SET_UP)
    raise HttpError(503, f"The payment provider '{settings.PAYMENTS_PROVIDER}' isn't built yet.")


@router.post("/directory/{listing_id}/tips")
def tip(request: HttpRequest, listing_id: str) -> dict[str, Any]:
    raise HttpError(
        503,
        "Tips aren't switched on yet: ArchiveHub hasn't set up a payment provider. You can "
        "still send an enquiry to thank them.",
    )
