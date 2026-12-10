"""Share a homepage post elsewhere (WP15 stage 4, ADR-056).

Every post gets a version for each place it can go. Bluesky and Mastodon can be connected
and posted to from here; nothing is sent until the writer presses Post and confirms, with
the exact words shown. Other sites open with the words filled in, or the words are copied.
A post can also be shared to one of ArchiveHub's own communities.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

from django.conf import settings
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from community.communities import NewPostIn, make_post
from core.models import audit
from publishing.check import check_post
from publishing.models import ImageRights, PageStatus, Post
from publishing.render import plain_text
from publishing.views import _body

from . import bluesky, mastodon, vault
from .formats import PLATFORMS, Source, compose, compose_all, measure_for
from .models import Platform, Share, ShareStatus, SocialAccount
from .net import ShareError
from .pictures import share_copy

router = Router()
OPEN_PICTURES = {ImageRights.OWN, ImageRights.PUBLIC_DOMAIN}


def _fail(e: ShareError):
    raise HttpError(e.status, e.message)


def _account_json(a: SocialAccount) -> dict[str, Any]:
    return {"id": str(a.id), "platform": a.platform, "platform_name": a.get_platform_display(),
            "handle": a.handle, "profile_url": a.profile_url,
            "needs_reconnect": a.needs_reconnect, "limits": a.limits,
            "last_used_at": a.last_used_at.isoformat() if a.last_used_at else None}  # fmt: skip


def _share_json(s: Share) -> dict[str, Any]:
    return {"id": str(s.id), "platform": s.platform, "destination": s.destination,
            "text": s.text, "pictures": s.pictures, "status": s.status, "url": s.url,
            "error": s.error, "created_at": s.created_at.isoformat(),
            "sent_at": s.sent_at.isoformat() if s.sent_at else None}  # fmt: skip


# --- Connected accounts ----------------------------------------------------------------


@router.get("/sharing/accounts")
def accounts(request: HttpRequest) -> dict[str, Any]:
    return {
        "enabled": vault.enabled(),
        "accounts": [_account_json(a) for a in request.user.social_accounts.all()],
    }


class BlueskyIn(Schema):
    handle: str
    app_password: str
    server: str = ""


@router.post("/sharing/bluesky", response={201: dict})
def connect_bluesky(request: HttpRequest, payload: BlueskyIn):
    try:
        a = bluesky.connect(request.user, payload.handle, payload.app_password, payload.server)
    except ShareError as e:
        _fail(e)
    audit(request.user, "sharing.connect", a, platform=a.platform)
    return Status(201, _account_json(a))


class MastodonIn(Schema):
    server: str


@router.post("/sharing/mastodon")
def connect_mastodon(request: HttpRequest, payload: MastodonIn) -> dict[str, str]:
    """Where to send the person to sign in on their server."""
    try:
        url, pending = mastodon.start(payload.server)
    except ShareError as e:
        _fail(e)
    request.session["mastodon_pending"] = {**pending, "at": timezone.now().timestamp()}
    return {"url": url}


@router.get("/sharing/mastodon/callback", response=None)
def mastodon_callback(request: HttpRequest, code: str = "", state: str = "", error: str = ""):
    """Mastodon sends people back here after they sign in (or decide not to)."""
    back = f"{settings.SITE_URL.rstrip('/')}/homepage/sharing"
    pending = request.session.pop("mastodon_pending", None)
    if error or not code:
        return HttpResponseRedirect(f"{back}?{urlencode({'error': 'Mastodon wasn’t connected.'})}")
    if pending and timezone.now().timestamp() - pending.get("at", 0) > 15 * 60:
        pending = None
    try:
        a = mastodon.finish(request.user, pending or {}, code, state)
    except ShareError as e:
        return HttpResponseRedirect(f"{back}?{urlencode({'error': e.message})}")
    audit(request.user, "sharing.connect", a, platform=a.platform)
    return HttpResponseRedirect(f"{back}?{urlencode({'connected': a.handle})}")


@router.delete("/sharing/accounts/{account_id}", response={204: None})
def disconnect(request: HttpRequest, account_id: UUID):
    a = get_object_or_404(SocialAccount, pk=account_id, user=request.user)
    if not vault.enabled():
        a.delete()
        return Status(204, None)
    (bluesky if a.platform == Platform.BLUESKY else mastodon).disconnect(a)
    audit(request.user, "sharing.disconnect", a, platform=a.platform)
    a.delete()
    return Status(204, None)


# --- A post, for each place ------------------------------------------------------------


def _post(request: HttpRequest, post_id: UUID) -> Post:
    return get_object_or_404(Post, pk=post_id, homepage__owner=request.user)


def _base(request: HttpRequest) -> str:
    return request.build_absolute_uri("/").rstrip("/")


def _link(base: str, p: Post) -> str:
    if p.status != PageStatus.PUBLISHED or not p.homepage.live:
        return ""
    return f"{base}/h/{p.homepage.slug}/{p.slug}/"


def _plain_lines(body: str) -> str:
    paragraphs = [plain_text(par) for par in body.split("\n\n")]
    return "\n\n".join(x for x in paragraphs if x)


def _pictures(p: Post) -> list:
    return [i for i in p.images.select_related("file").order_by("order", "created_at")
            if i.file.kind == "image"]  # fmt: skip


def source(base: str, p: Post) -> Source:
    """The post as the formatter needs it. `base` is the site's address, for links."""
    link = _link(base, p)
    html = ""
    if p.kind in ("article", "wiki"):
        html = str(_body(p.homepage, p)).replace('src="/h/', f'src="{base}/h/')
        html = html.replace('href="/h/', f'href="{base}/h/')
    return Source(kind=p.kind, title=p.title, summary=p.summary, body=_plain_lines(p.body),
                  link=link, pictures=len(_pictures(p)), html=html)  # fmt: skip


@router.get("/home/posts/{post_id}/share")
def share_options(request: HttpRequest, post_id: UUID) -> dict[str, Any]:
    p = _post(request, post_id)
    if p.status != PageStatus.PUBLISHED:
        raise HttpError(409, "Publish the post on your homepage first. Sharing uses what you "
                        "approved there.")  # fmt: skip
    src = source(_base(request), p)
    linked = request.user.social_accounts.all()
    limits = {a.platform: a.limits for a in linked}
    result = check_post(p, request.user)
    return {
        "title": p.title,
        "link": src.link,
        "link_note": ""
        if src.link
        else "Your homepage isn't switched on, so there's no link "
        "to share yet. Switch it on to add one.",
        "versions": compose_all(src, limits),
        "accounts": [_account_json(a) for a in linked],
        "connect_enabled": vault.enabled(),
        "warnings": result["warnings"],
        "blockers": result["blockers"],
        "pictures": [
            {
                "id": str(i.id),
                "name": i.file.name,
                "rights": i.rights,
                "credit": i.credit,
                "open": i.rights in OPEN_PICTURES,
            }
            for i in _pictures(p)
        ],  # fmt: skip
        "shares": [_share_json(s) for s in p.shares.all()[:50]],
    }


class ShareIn(Schema):
    account_id: UUID
    text: str
    with_pictures: bool = True
    confirm: bool = False
    confirm_warnings: bool = False
    pictures_allowed: bool = False
    again: bool = False


@router.post("/home/posts/{post_id}/share", response={201: dict})
def share(request: HttpRequest, post_id: UUID, payload: ShareIn):
    """Post to a connected account, now. Only on the writer's own confirmation."""
    p = _post(request, post_id)
    a = get_object_or_404(SocialAccount, pk=payload.account_id, user=request.user)
    if p.status != PageStatus.PUBLISHED:
        raise HttpError(409, "Publish the post on your homepage first.")
    if not payload.confirm:
        raise HttpError(400, "Confirm you want to post this now.")
    result = check_post(p, request.user)
    if not result["ok"]:
        raise HttpError(422, " ".join(b["text"] for b in result["blockers"]))
    if result["warnings"] and not payload.confirm_warnings:
        raise HttpError(409, " ".join(w["text"] for w in result["warnings"]))
    text = payload.text.strip()
    src = source(_base(request), p)
    version = compose(a.platform, src, a.limits)
    if not text:
        raise HttpError(422, "Write something to post.")
    limit = version["limit"]
    if limit and measure_for(a.platform, a.limits)(text) > limit:
        raise HttpError(422, f"That's longer than {PLATFORMS[a.platform]['name']} allows "
                        f"({limit} characters).")  # fmt: skip
    pics = _pictures(p) if payload.with_pictures else []
    if any(i.rights not in OPEN_PICTURES for i in pics) and not payload.pictures_allowed:
        raise HttpError(409, "Some pictures are shared with permission. Confirm the permission "
                        "covers posting them here too, or leave the pictures out.")  # fmt: skip
    recent = Share.objects.filter(post=p, account=a, status__in=[ShareStatus.SENDING,
                                                                 ShareStatus.SENT])  # fmt: skip
    if recent.filter(
        status=ShareStatus.SENDING, created_at__gte=timezone.now() - timedelta(minutes=2)
    ).exists():
        raise HttpError(409, "This is already being posted. Wait a moment.")
    done = recent.filter(status=ShareStatus.SENT).first()
    if done and not payload.again:
        raise HttpError(409, f"You've already posted this to {a.handle}: {done.url}")
    s = Share.objects.create(post=p, account=a, platform=a.platform, destination=a.handle,
                             text=text, pictures=len(pics[:4]), status=ShareStatus.SENDING,
                             by=request.user)  # fmt: skip
    try:
        files = []
        for i in pics[:4]:
            data, w, h = share_copy(i.file)
            files.append((data, w, h, i.caption or p.title))
        if a.platform == Platform.BLUESKY:
            card = None
            if src.link and not files:
                card = {"uri": src.link, "title": p.title,
                        "description": p.summary or plain_text(p.body)[:300]}  # fmt: skip
                first = _pictures(p)[:1]
                if first and first[0].rights in OPEN_PICTURES:
                    card["thumb"] = share_copy(first[0].file, max_bytes=900_000, side=1200)[0]
            url = bluesky.post(a, text, files, card)
        else:
            url = mastodon.post(a, text, files, key=str(s.id))
    except ShareError as e:
        s.status, s.error = ShareStatus.FAILED, e.message[:500]
        s.save(update_fields=["status", "error", "updated_at"])
        _fail(e)
    s.status, s.url, s.sent_at = ShareStatus.SENT, url, timezone.now()
    s.save(update_fields=["status", "url", "sent_at", "updated_at"])
    a.last_used_at = s.sent_at
    a.save(update_fields=["last_used_at", "updated_at"])
    audit(request.user, "sharing.post", p, platform=a.platform, url=url, pictures=s.pictures)
    return Status(201, _share_json(s))


class CommunityShareIn(Schema):
    community: str
    title: str = ""
    comment: str = ""


@router.post("/home/posts/{post_id}/share/community", response={201: dict})
def share_to_community(request: HttpRequest, post_id: UUID, payload: CommunityShareIn):
    """Share the post to one of ArchiveHub's communities, as a link post."""
    p = _post(request, post_id)
    link = _link(_base(request), p)
    if not link:
        raise HttpError(409, "Publish the post and switch your homepage on first, so the link "
                        "works.")  # fmt: skip
    body = payload.comment.strip() or p.summary or plain_text(p.body)[:500]
    result = make_post(request.user, payload.community, NewPostIn(
        title=(payload.title.strip() or p.title)[:200], kind="link", body=body, link_url=link,
    ), own_link=True)  # fmt: skip
    data = result.value
    audit(request.user, "sharing.community", p, community=payload.community)
    return Status(201, {"id": data["id"], "url": f"/forums/threads/{data['id']}"})
