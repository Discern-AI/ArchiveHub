"""Posting to Mastodon. People sign in on their own server (OAuth with PKCE), which gives us
a token that can only post and upload media. The token is kept encrypted, and revoked at
their server when they disconnect."""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
from urllib.parse import urlencode

from django.conf import settings

from . import net, vault
from .models import MastodonApp, Platform, SocialAccount
from .net import ShareError

SCOPES = "read:accounts write:statuses write:media"


def redirect_uri() -> str:
    return f"{settings.SITE_URL.rstrip('/')}/api/v1/sharing/mastodon/callback"


def _error(r: net.Response, server: str, doing: str) -> ShareError:
    data = r.json()
    msg = data.get("error_description") or data.get("error") or f"error {r.status}"
    return ShareError(f"{server} couldn't {doing}: {msg}", 502 if r.status >= 500 else 422)


def _app(server: str) -> MastodonApp:
    app = MastodonApp.objects.filter(server=server).first()
    if app and app.redirect_uri == redirect_uri():
        return app
    r = net.call("POST", f"https://{server}/api/v1/apps", json_body={
        "client_name": "ArchiveHub", "redirect_uris": redirect_uri(), "scopes": SCOPES,
        "website": settings.SITE_URL,
    })  # fmt: skip
    if not r.ok:
        raise _error(r, server, "register ArchiveHub")
    data = r.json()
    app, _ = MastodonApp.objects.update_or_create(server=server, defaults={
        "client_id": data["client_id"], "client_secret": vault.seal(data["client_secret"]),
        "redirect_uri": redirect_uri(),
    })  # fmt: skip
    return app


def start(server_text: str) -> tuple[str, dict[str, str]]:
    """The address to send the person to, and what to remember until they come back."""
    server = net.clean_host(server_text)
    vault.seal("check")  # fail early if connecting is switched off
    app = _app(server)
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
    url = f"https://{server}/oauth/authorize?" + urlencode({
        "response_type": "code", "client_id": app.client_id, "redirect_uri": app.redirect_uri,
        "scope": SCOPES, "state": state, "code_challenge": challenge.decode().rstrip("="),
        "code_challenge_method": "S256",
    })  # fmt: skip
    return url, {"server": server, "state": state, "verifier": verifier}


def finish(user, pending: dict[str, str], code: str, state: str) -> SocialAccount:
    if not pending or not secrets.compare_digest(pending.get("state", ""), state or ""):
        raise ShareError("That sign-in didn't start here, or took too long. Try again.", 400)
    server = pending["server"]
    app = MastodonApp.objects.get(server=server)
    r = net.call("POST", f"https://{server}/oauth/token", form={
        "grant_type": "authorization_code", "code": code, "client_id": app.client_id,
        "client_secret": vault.unseal(app.client_secret), "redirect_uri": app.redirect_uri,
        "code_verifier": pending["verifier"], "scope": SCOPES,
    })  # fmt: skip
    if not r.ok:
        raise _error(r, server, "finish signing in")
    token = r.json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    me = net.call("GET", f"https://{server}/api/v1/accounts/verify_credentials", headers=auth)
    if not me.ok:
        raise _error(me, server, "say who you are")
    acct = me.json()
    limits = {"max_characters": 500, "url_chars": 23, "max_media": 4}
    inst = net.call("GET", f"https://{server}/api/v2/instance")
    if inst.ok:
        conf = (inst.json().get("configuration") or {}).get("statuses") or {}
        limits = {
            "max_characters": int(conf.get("max_characters") or 500),
            "url_chars": int(conf.get("characters_reserved_per_url") or 23),
            "max_media": int(conf.get("max_media_attachments") or 4),
        }
    account, _ = SocialAccount.objects.update_or_create(
        user=user, platform=Platform.MASTODON, remote_id=f"{acct['id']}@{server}",
        defaults={
            "handle": f"@{acct['username']}@{server}", "server": server,
            "profile_url": acct.get("url", ""), "secret": vault.seal(token),
            "needs_reconnect": False, "limits": limits,
        },
    )  # fmt: skip
    return account


def _auth(account: SocialAccount) -> dict[str, str]:
    return {"Authorization": f"Bearer {vault.unseal(account.secret)}"}


def _check_auth(r: net.Response, account: SocialAccount) -> None:
    if r.status == 401:
        account.needs_reconnect = True
        account.save(update_fields=["needs_reconnect", "updated_at"])
        raise ShareError(f"{account.server} asked you to sign in again. Connect the account "
                         "again; nothing was posted.", 409)  # fmt: skip


def _upload(account: SocialAccount, data: bytes, alt: str) -> str:
    server = account.server
    r = net.call("POST", f"https://{server}/api/v2/media", headers=_auth(account),
                 form={"description": alt[:1500]},
                 files={"file": ("picture.jpg", data, "image/jpeg")})  # fmt: skip
    _check_auth(r, account)
    if not r.ok:
        raise _error(r, server, "take the picture")
    media = r.json()
    if r.status == 202:  # still processing
        for _ in range(15):
            time.sleep(1)
            poll = net.call("GET", f"https://{server}/api/v1/media/{media['id']}",
                            headers=_auth(account))  # fmt: skip
            if poll.status == 200:
                break
            if poll.status != 206:
                raise _error(poll, server, "process the picture")
        else:
            raise ShareError(f"{server} is taking too long with the picture. Nothing was "
                             "posted; try again.", 504)  # fmt: skip
    return str(media["id"])


def post(account: SocialAccount, text: str, pictures: list[tuple[bytes, int, int, str]],
         key: str) -> str:  # fmt: skip
    """Post `text` with pictures (bytes, width, height, alt). `key` stops a retry posting
    twice. Returns the post's address."""
    max_media = int(account.limits.get("max_media", 4))
    media_ids = [_upload(account, data, alt) for data, _w, _h, alt in pictures[:max_media]]
    r = net.call("POST", f"https://{account.server}/api/v1/statuses",
                 headers={**_auth(account), "Idempotency-Key": key},
                 json_body={"status": text, "media_ids": media_ids,
                            "visibility": "public"})  # fmt: skip
    _check_auth(r, account)
    if not r.ok:
        raise _error(r, account.server, "post it")
    data = r.json()
    return data.get("url") or data.get("uri") or account.profile_url


def disconnect(account: SocialAccount) -> None:
    app = MastodonApp.objects.filter(server=account.server).first()
    if app is None:
        return
    try:
        net.call("POST", f"https://{account.server}/oauth/revoke", form={
            "client_id": app.client_id, "client_secret": vault.unseal(app.client_secret),
            "token": vault.unseal(account.secret),
        })  # fmt: skip
    except ShareError:
        pass
