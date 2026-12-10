"""Posting to Bluesky through its open API (the AT Protocol), with an app password.

The app password is used once, to start a session, and never stored. We keep only the
session's refresh token, encrypted, and swap it for a new one each time we post.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from . import net, vault
from .formats import link_facets
from .models import Platform, SocialAccount
from .net import ShareError

ENTRYWAY = "bsky.social"
APP_PASSWORD = re.compile(r"^[a-z0-9]{4}(-[a-z0-9]{4}){3}$")


def _xrpc(server: str, method: str) -> str:
    return f"https://{server}/xrpc/{method}"


def _pds(session: dict[str, Any], fallback: str) -> str:
    for svc in (session.get("didDoc") or {}).get("service", []) or []:
        if str(svc.get("id", "")).endswith("#atproto_pds"):
            m = re.match(r"^https://([^/:]+)/?$", str(svc.get("serviceEndpoint", "")))
            if m:
                return m.group(1).lower()
    return fallback


def _error(r: net.Response, doing: str) -> ShareError:
    data = r.json()
    msg = data.get("message") or data.get("error") or f"error {r.status}"
    return ShareError(f"Bluesky couldn't {doing}: {msg}", 502 if r.status >= 500 else 422)


def connect(user, handle: str, app_password: str, server: str = "") -> SocialAccount:
    if not vault.enabled():
        raise ShareError("Connecting accounts isn't switched on for this site yet.", 503)
    identifier = handle.strip().lstrip("@")
    password = app_password.strip().lower()
    if not identifier:
        raise ShareError("Give your Bluesky handle, like name.bsky.social.", 422)
    if not APP_PASSWORD.match(password):
        raise ShareError("Use an app password (it looks like abcd-efgh-ijkl-mnop), not your "
                         "Bluesky password. Make one in Bluesky under Settings, Privacy and "
                         "security, App passwords.", 422)  # fmt: skip
    entry = net.clean_host(server) if server.strip() else ENTRYWAY
    r = net.call("POST", _xrpc(entry, "com.atproto.server.createSession"),
                 json_body={"identifier": identifier, "password": password})  # fmt: skip
    if r.status in (400, 401):
        raise ShareError("Bluesky didn't accept that handle and app password.", 422)
    if not r.ok:
        raise _error(r, "sign you in")
    s = r.json()
    if s.get("active") is False:
        raise ShareError("Bluesky says this account isn't active.", 422)
    account, _ = SocialAccount.objects.update_or_create(
        user=user, platform=Platform.BLUESKY, remote_id=s["did"],
        defaults={
            "handle": f"@{s['handle']}", "server": _pds(s, entry),
            "profile_url": f"https://bsky.app/profile/{s['handle']}",
            "secret": vault.seal(s["refreshJwt"]), "needs_reconnect": False,
            "limits": {"max_characters": 300, "max_media": 4},
        },
    )  # fmt: skip
    return account


def _session(account: SocialAccount) -> dict[str, Any]:
    """A fresh session. Bluesky hands back a new refresh token each time; keep it."""
    r = net.call("POST", _xrpc(account.server, "com.atproto.server.refreshSession"),
                 headers={"Authorization": f"Bearer {vault.unseal(account.secret)}"})  # fmt: skip
    if r.status in (400, 401):
        account.needs_reconnect = True
        account.save(update_fields=["needs_reconnect", "updated_at"])
        raise ShareError("Bluesky asked you to sign in again. Connect the account again; "
                         "nothing was posted.", 409)  # fmt: skip
    if not r.ok:
        raise _error(r, "start a session")
    s = r.json()
    account.secret = vault.seal(s["refreshJwt"])
    account.save(update_fields=["secret", "updated_at"])
    return s


def _upload(account: SocialAccount, token: str, data: bytes) -> dict[str, Any]:
    r = net.call("POST", _xrpc(account.server, "com.atproto.repo.uploadBlob"),
                 headers={"Authorization": f"Bearer {token}"}, data=data,
                 content_type="image/jpeg")  # fmt: skip
    if not r.ok:
        raise _error(r, "take the picture")
    return r.json()["blob"]


def post(
    account: SocialAccount,
    text: str,
    pictures: list[tuple[bytes, int, int, str]],
    card: dict[str, Any] | None,
) -> str:
    """Post `text` with up to 4 pictures (bytes, width, height, alt), or else a link card.
    Returns the post's address on bsky.app."""
    s = _session(account)
    token = s["accessJwt"]
    record: dict[str, Any] = {
        "$type": "app.bsky.feed.post",
        "text": text,
        "createdAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    }
    facets = link_facets(text)
    if facets:
        record["facets"] = facets
    if pictures:
        record["embed"] = {
            "$type": "app.bsky.embed.images",
            "images": [
                {"image": _upload(account, token, data), "alt": alt[:2000],
                 "aspectRatio": {"width": w, "height": h}}
                for data, w, h, alt in pictures[:4]
            ],
        }  # fmt: skip
    elif card:
        external = {"uri": card["uri"], "title": card["title"][:300],
                    "description": card.get("description", "")[:1000]}  # fmt: skip
        if card.get("thumb"):
            external["thumb"] = _upload(account, token, card["thumb"])
        record["embed"] = {"$type": "app.bsky.embed.external", "external": external}
    r = net.call("POST", _xrpc(account.server, "com.atproto.repo.createRecord"),
                 headers={"Authorization": f"Bearer {token}"},
                 json_body={"repo": s["did"], "collection": "app.bsky.feed.post",
                            "record": record})  # fmt: skip
    if not r.ok:
        raise _error(r, "post it")
    rkey = r.json()["uri"].rsplit("/", 1)[-1]
    return f"https://bsky.app/profile/{s['did']}/post/{rkey}"


def disconnect(account: SocialAccount) -> None:
    """End the session at Bluesky too, if it's still valid. Best effort."""
    try:
        net.call("POST", _xrpc(account.server, "com.atproto.server.deleteSession"),
                 headers={"Authorization": f"Bearer {vault.unseal(account.secret)}"})  # fmt: skip
    except ShareError:
        pass
