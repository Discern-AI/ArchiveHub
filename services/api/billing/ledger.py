"""Spending and refunding credits for confirmed jobs (ADR-053).

Only active when CREDITS_CHARGING is on; until the owner sets prices, jobs keep
recording their estimates without taking anything. Every entry has an idempotency key, so
a retried confirmation or a job that fails twice can never charge or refund twice.
"""

from __future__ import annotations

from django.conf import settings
from django.db import IntegrityError, transaction

from .models import EntryKind, LedgerEntry, balance


class NotEnoughCredits(Exception):
    def __init__(self, needed: int, available: int):
        super().__init__(f"needs {needed}, has {available}")
        self.needed, self.available = needed, available


def _add(user, kind: str, credits: int, reason: str, reference: str, key: str,
         created_by=None) -> LedgerEntry | None:  # fmt: skip
    try:
        with transaction.atomic():
            return LedgerEntry.objects.create(
                user=user, kind=kind, credits=credits, reason=reason[:300],
                reference=reference, idempotency_key=key, created_by=created_by,
            )  # fmt: skip
    except IntegrityError:
        return None  # already recorded


def charge_job(job) -> bool:
    """Take the job's estimate from whoever confirmed it. Returns True if charged."""
    if not settings.CREDITS_CHARGING or job.estimate_credits <= 0:
        return False
    user = job.confirmed_by or job.requested_by
    with transaction.atomic():
        # Lock this person's entries so two confirmations can't both spend the last credit.
        list(LedgerEntry.objects.select_for_update().filter(user=user).values_list("id"))
        have = balance(user)
        if have < job.estimate_credits:
            raise NotEnoughCredits(job.estimate_credits, have)
        entry = _add(
            user, EntryKind.SPEND, -job.estimate_credits,
            f"{job.get_kind_display()}: {job.file.name}", f"job:{job.id}", f"job:{job.id}:spend",
        )  # fmt: skip
    return entry is not None


def refund_job(job, why: str) -> bool:
    """Give back what a failed job took. Safe to call more than once."""
    spent = LedgerEntry.objects.filter(idempotency_key=f"job:{job.id}:spend").first()
    if spent is None:
        return False
    entry = _add(
        spent.user, EntryKind.REFUND, -spent.credits, f"Refund: {why}"[:300],
        f"job:{job.id}", f"job:{job.id}:refund",
    )  # fmt: skip
    return entry is not None


def grant(user, credits: int, reason: str, key: str, by=None) -> LedgerEntry | None:
    return _add(user, EntryKind.GRANT, credits, reason, "", key, created_by=by)
