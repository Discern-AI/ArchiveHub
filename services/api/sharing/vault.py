"""Encrypting the tokens of connected accounts (ADR-056)."""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

from .net import ShareError


def _fernet() -> Fernet | None:
    key = settings.SOCIAL_TOKEN_KEY
    if not key and settings.SOCIAL_TOKEN_KEY_FROM_SECRET:
        digest = hashlib.sha256(b"archivehub-social-tokens:" + settings.SECRET_KEY.encode())
        key = base64.urlsafe_b64encode(digest.digest()).decode()
    if not key:
        return None
    try:
        return Fernet(key.encode())
    except ValueError:
        return None


def enabled() -> bool:
    return _fernet() is not None


def seal(text: str) -> str:
    f = _fernet()
    if f is None:
        raise ShareError("Connecting accounts isn't switched on for this site yet.", 503)
    return f.encrypt(text.encode()).decode()


def unseal(token: str) -> str:
    f = _fernet()
    if f is None:
        raise ShareError("Connecting accounts isn't switched on for this site yet.", 503)
    try:
        return f.decrypt(token.encode()).decode()
    except InvalidToken as e:
        raise ShareError("This connection can't be used any more. Connect the account again.",
                         409) from e  # fmt: skip
