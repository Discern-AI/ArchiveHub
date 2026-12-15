"""Keys that let a person's own AI tool read one project (WP16 stage 7, ADR-063).

Read-only by the owner's decision (15 Dec 2026). Only a hash of each key is stored; the key
itself is shown once. A key works only while its maker can still see the project.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import BaseModel

PREFIX = "ahk_"
KEY_DAYS = 365


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _expiry():
    return timezone.now() + timedelta(days=KEY_DAYS)


class ConnectionKey(BaseModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE)
    name = models.CharField(max_length=80)
    hint = models.CharField(
        max_length=16, help_text="The key's first characters, to tell keys apart"
    )
    key_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField(default=_expiry)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @classmethod
    def make(cls, user, project, name: str) -> tuple[ConnectionKey, str]:
        key = PREFIX + secrets.token_urlsafe(32)
        made = cls.objects.create(
            user=user, project=project, name=name, hint=key[:10], key_hash=hash_key(key)
        )
        return made, key

    @property
    def active(self) -> bool:
        return self.revoked_at is None and self.expires_at > timezone.now()
