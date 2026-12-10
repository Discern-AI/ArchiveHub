"""Accounts on other sites that people connect, and what they've posted there (ADR-056)."""

from __future__ import annotations

from django.conf import settings
from django.db import models

from core.models import BaseModel


class Platform(models.TextChoices):
    BLUESKY = "bluesky", "Bluesky"
    MASTODON = "mastodon", "Mastodon"


class SocialAccount(BaseModel):
    """A connected account. Only a token is kept, encrypted; never a password."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_accounts"
    )
    platform = models.CharField(max_length=12, choices=Platform.choices)
    handle = models.CharField(max_length=300)
    profile_url = models.URLField(max_length=500, blank=True)
    server = models.CharField(max_length=253, help_text="The Bluesky PDS or Mastodon server")
    remote_id = models.CharField(max_length=300, help_text="The DID or Mastodon account id")
    secret = models.TextField(help_text="Encrypted refresh or access token")
    limits = models.JSONField(default=dict, blank=True)
    needs_reconnect = models.BooleanField(default=False)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "platform", "remote_id"], name="one_connection_per_account"
            )
        ]
        ordering = ["platform", "handle"]


class MastodonApp(BaseModel):
    """ArchiveHub's registration with one Mastodon server."""

    server = models.CharField(max_length=253, unique=True)
    client_id = models.CharField(max_length=300)
    client_secret = models.TextField(help_text="Encrypted")
    redirect_uri = models.URLField(max_length=500)


class ShareStatus(models.TextChoices):
    SENDING = "sending", "Sending"
    SENT = "sent", "Posted"
    FAILED = "failed", "Not posted"


class Share(BaseModel):
    """One post sent to one account, with exactly the words that went."""

    post = models.ForeignKey("publishing.Post", on_delete=models.CASCADE, related_name="shares")
    account = models.ForeignKey(
        SocialAccount, null=True, on_delete=models.SET_NULL, related_name="shares"
    )
    platform = models.CharField(max_length=12, choices=Platform.choices)
    destination = models.CharField(max_length=300, help_text="The account, as it was then")
    text = models.TextField()
    pictures = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=10, choices=ShareStatus.choices)
    url = models.URLField(max_length=500, blank=True)
    error = models.CharField(max_length=500, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                           related_name="+")  # fmt: skip
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
