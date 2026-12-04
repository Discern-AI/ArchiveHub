"""Credits (SPEC §10): an append-only ledger. A balance is the sum of a person's entries;
nothing is ever edited or deleted, mistakes are put right with a new entry."""

from django.conf import settings
from django.db import models
from django.db.models import Sum


class EntryKind(models.TextChoices):
    GRANT = "grant", "Given by ArchiveHub"
    PURCHASE = "purchase", "Bought"
    SPEND = "spend", "Used"
    REFUND = "refund", "Refunded"
    ADJUSTMENT = "adjustment", "Correction"


class LedgerEntry(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ledger"
    )
    kind = models.CharField(max_length=12, choices=EntryKind.choices)
    credits = models.IntegerField()  # positive adds, negative takes away
    reason = models.CharField(max_length=300)
    reference = models.CharField(max_length=100, blank=True)  # e.g. "job:<id>"
    # The same event can never be recorded twice (retries, double clicks).
    idempotency_key = models.CharField(max_length=120, unique=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )  # fmt: skip

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.credits:+d} {self.kind} ({self.reason})"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError("Ledger entries can't be changed; add a correcting entry.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Ledger entries can't be deleted; add a correcting entry.")


def balance(user) -> int:
    return LedgerEntry.objects.filter(user=user).aggregate(t=Sum("credits"))["t"] or 0
