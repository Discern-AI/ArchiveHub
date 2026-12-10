"""Communities (WP15 stage 3, ADR-055): Reddit-style forums on top of WP8's safety tools.

A community (the `Category` model) has members, moderators, rules and flairs. A post (a
`Thread`) is text, a link, a picture or a video; its words are its first `ForumPost` and
the other posts are comments, threaded by `parent`. People vote posts and comments up or
down; feeds sort by hot, new, top or active. Reports, blocks, the site's moderators and
the moderation log are the same as before, and community moderators can act within
their own community.
"""

from __future__ import annotations

import math
import re
from datetime import timedelta
from typing import Any, Literal
from uuid import UUID

from django.db import transaction
from django.db.models import F, Q, Sum
from django.http import FileResponse, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from accounts.models import User
from archive.models import Derivative, FileAsset

from .api import _blocked_ids, _clean, _membership, _require_can_post, public_name
from .models import (
    Block,
    Category,
    CommunityBan,
    CommunityMember,
    CommunityTopic,
    Flair,
    ForumPost,
    ModerationAction,
    Report,
    ReportStatus,
    Role,
    SavedPost,
    Thread,
    Vote,
    is_moderator,
)

router = Router()
PAGE = 25
MAX_BODY = 10_000
FLAIR_COLOURS = ("green", "blue", "plum", "rust", "gold", "grey")
RESERVED = {
    "new", "all", "feed", "saved", "replies", "threads", "c", "u", "mod", "settings", "communities",
}  # fmt: skip
CREATE_PER_WEEK = 3


# --- Who can do what -------------------------------------------------------------------


def _role(user, c: Category) -> str | None:
    if not user.is_authenticated:
        return None
    return (
        CommunityMember.objects.filter(community=c, user=user)
        .values_list("role", flat=True)
        .first()
    )


def can_moderate(user, c: Category) -> bool:
    return is_moderator(user) or _role(user, c) in (Role.MODERATOR, Role.OWNER)


def _ban(user, c: Category) -> CommunityBan | None:
    for b in CommunityBan.objects.filter(community=c, user=user).order_by("-created_at"):
        if b.active:
            return b
    return None


def _require_can_post_in(user, c: Category) -> None:
    _require_can_post(user)
    if c.hidden:
        raise HttpError(404, "That community wasn't found.")
    b = _ban(user, c)
    if b:
        local = timezone.localtime(b.until) if b.until else None
        until = f" until {local.day} {local:%B %Y}" if local else ""
        raise HttpError(403, f"You can't post in {c.name}{until}: {b.reason}")
    if c.restricted and not can_moderate(user, c):
        raise HttpError(403, f"Only {c.name}'s moderators can start posts there.")


def _communities(user):
    qs = Category.objects.all()
    return qs if is_moderator(user) else qs.filter(hidden=False)


def _community(user, slug: str) -> Category:
    return get_object_or_404(_communities(user), slug=slug)


def _visible_posts(user):
    qs = Thread.objects.select_related("category", "author", "flair", "media")
    if is_moderator(user):
        return qs
    moderated = CommunityMember.objects.filter(
        user=user, role__in=[Role.MODERATOR, Role.OWNER]
    ).values("community_id")
    return (
        qs.filter(category__hidden=False)
        .filter(Q(hidden=False) | Q(category_id__in=moderated))
        .exclude(author__in=_blocked_ids(user))
    )


# --- Output ----------------------------------------------------------------------------


def _my_votes(user, kind: str, ids) -> dict[str, int]:
    return {str(o): v for o, v in Vote.objects.filter(user=user, kind=kind, object_id__in=list(ids))
            .values_list("object_id", "value")}  # fmt: skip


def _community_json(c: Category, user, counts: dict | None = None) -> dict[str, Any]:
    role = _role(user, c)
    return {
        "slug": c.slug, "name": c.name, "description": c.description, "topic": c.topic,
        "topic_label": CommunityTopic(c.topic).label if c.topic else "",
        "members": (counts or {}).get("members", c.members.count()),
        "joined": role is not None, "role": role, "restricted": c.restricted,
        "official": c.created_by_id is None, "hidden": c.hidden,
    }  # fmt: skip


def _media_url(t: Thread) -> str:
    return f"/api/v1/forum-media/{t.id}" if t.media_id else ""


def _post_json(t: Thread, user, vote: int = 0, saved: bool = False, opening=None) -> dict:
    hidden_from_viewer = t.hidden and not can_moderate(user, t.category)
    out = {
        "id": str(t.id), "kind": t.kind,
        "title": "Hidden post" if hidden_from_viewer else t.title,
        "community": t.category.slug, "community_name": t.category.name,
        "author": public_name(t.author), "author_id": str(t.author_id) if t.author_id else None,
        "mine": t.author_id == user.id,
        "score": t.score, "vote": vote, "saved": saved, "comments": t.comment_count,
        "link_url": "" if hidden_from_viewer else t.link_url,
        "link_host": re.sub(r"^www\.", "", t.link_url.split("/")[2]) if t.link_url else "",
        "media_url": "" if hidden_from_viewer else _media_url(t),
        "media_kind": t.media.kind if t.media_id else "",
        "media_credit": t.media_credit, "media_rights": t.media_rights,
        "flair": {"id": str(t.flair.id), "name": t.flair.name, "colour": t.flair.colour}
        if t.flair_id else None,
        "pinned": t.pinned, "locked": t.locked, "hidden": t.hidden,
        "hidden_note": (t.hidden_reason or "Hidden by a moderator.") if t.hidden else "",
        "created_at": t.created_at.isoformat(), "last_post_at": t.last_post_at.isoformat(),
    }  # fmt: skip
    if opening is not None:
        out["body"] = "" if hidden_from_viewer or opening.hidden else opening.body
        out["edited"] = opening.edited_at is not None
        out["opening_id"] = str(opening.id)
    else:
        first = t.posts.order_by("created_at").first()
        out["excerpt"] = "" if hidden_from_viewer or not first or first.hidden else first.body[:300]
    return out


def _posts_page(user, qs, page: int) -> dict[str, Any]:
    rows = list(qs)
    page = max(page, 1)
    chunk = rows[(page - 1) * PAGE : page * PAGE]
    votes = _my_votes(user, "thread", [t.id for t in chunk])
    saved = set(SavedPost.objects.filter(user=user, thread__in=chunk).values_list(
        "thread_id", flat=True))  # fmt: skip
    return {
        "posts": [_post_json(t, user, votes.get(str(t.id), 0), t.id in saved) for t in chunk],
        "next_page": page + 1 if len(rows) > page * PAGE else None,
    }


def hot(score: int, created) -> float:
    """Newer and better-scored posts first; a post's lift fades over about a day."""
    order = math.log10(max(abs(score), 1))
    sign = 1 if score > 0 else -1 if score < 0 else 0
    return sign * order + created.timestamp() / 45000


TOP_SINCE = {"day": 1, "week": 7, "month": 31, "year": 366}


def _sorted(qs, sort: str, t: str, pinned_first: bool = False):
    if sort == "new":
        qs = qs.order_by("-created_at")
    elif sort == "top":
        if t in TOP_SINCE:
            qs = qs.filter(created_at__gte=timezone.now() - timedelta(days=TOP_SINCE[t]))
        qs = qs.order_by("-score", "-created_at")
    elif sort == "active":
        qs = qs.order_by("-last_post_at")
    else:  # hot: rank the most recent thousand in Python
        rows = sorted(qs.order_by("-created_at")[:1000], key=lambda x: -hot(x.score, x.created_at))
        return sorted(rows, key=lambda x: not x.pinned) if pinned_first else rows
    rows = list(qs[:1000])
    return sorted(rows, key=lambda x: not x.pinned) if pinned_first else rows


Sort = Literal["hot", "new", "top", "active"]
Span = Literal["day", "week", "month", "year", "all"]


# --- Communities -----------------------------------------------------------------------


@router.get("/communities")
def list_communities(request: HttpRequest, q: str = "", topic: str = "", mine: bool = False):
    qs = _communities(request.user)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
    if topic:
        qs = qs.filter(topic=topic)
    if mine:
        qs = qs.filter(members__user=request.user)
    out = [_community_json(c, request.user) for c in qs[:200]]
    out.sort(key=lambda c: (not c["joined"], -c["members"], c["name"]))
    return {
        "communities": out,
        "topics": [{"value": v, "label": label} for v, label in CommunityTopic.choices],
    }


class CommunityIn(Schema):
    name: str
    slug: str = ""
    description: str = ""
    topic: Literal["place", "family", "period", "records", "subject", "other"] = "other"
    about: str = ""
    rules: list[str] = []


def _rules(rules: list[str]) -> list[str]:
    out = [" ".join(r.split())[:300] for r in rules if r.strip()]
    if len(out) > 15:
        raise HttpError(422, "A community can have up to 15 rules.")
    return out


@router.post("/communities", response={201: dict})
def create_community(request: HttpRequest, payload: CommunityIn):
    """Anyone who has accepted the forum rules can start a community and run it."""
    _require_can_post(request.user)
    name = _clean(payload.name, 100, "name")
    slug = slugify(payload.slug or name)[:60]
    if len(slug) < 3 or slug in RESERVED:
        raise HttpError(422, "Choose a name or address of at least 3 letters or numbers.")
    if Category.objects.filter(slug=slug).exists():
        raise HttpError(409, "There's already a community at that address. Join it, or choose "
                        "another name.")  # fmt: skip
    week = timezone.now() - timedelta(days=7)
    if Category.objects.filter(created_by=request.user, created_at__gte=week).count() >= (
        CREATE_PER_WEEK
    ):
        raise HttpError(429, f"You can start up to {CREATE_PER_WEEK} communities a week.")
    with transaction.atomic():
        c = Category.objects.create(
            slug=slug, name=name, description=payload.description.strip()[:300],
            topic=payload.topic, about=payload.about.strip()[:5000],
            community_rules=_rules(payload.rules), created_by=request.user, order=100,
        )  # fmt: skip
        CommunityMember.objects.create(community=c, user=request.user, role=Role.OWNER)
    return Status(201, _community_json(c, request.user))


@router.get("/communities/{slug}")
def community(request: HttpRequest, slug: str) -> dict[str, Any]:
    c = _community(request.user, slug)
    mods = CommunityMember.objects.filter(community=c, role__in=[Role.MODERATOR, Role.OWNER])
    ban = _ban(request.user, c)
    m = _membership(request.user)
    return {
        **_community_json(c, request.user),
        "about": c.about, "rules": c.community_rules,
        "moderators": [{"id": str(x.user_id), "name": public_name(x.user), "role": x.role}
                       for x in mods.select_related("user")],
        "flairs": [{"id": str(f.id), "name": f.name, "colour": f.colour} for f in c.flairs.all()],
        "can_moderate": can_moderate(request.user, c),
        "can_post": m.rules_accepted_at is not None and not m.suspended and not ban
        and (not c.restricted or can_moderate(request.user, c)),
        "banned": {"reason": ban.reason, "until": ban.until} if ban else None,
        "posts": c.threads.filter(hidden=False).count(),
        "created_at": c.created_at.isoformat(),
    }  # fmt: skip


class CommunityEdit(Schema):
    description: str | None = None
    about: str | None = None
    rules: list[str] | None = None
    topic: Literal["place", "family", "period", "records", "subject", "other"] | None = None
    restricted: bool | None = None


def _require_mod(user, c: Category) -> None:
    if not can_moderate(user, c):
        raise HttpError(403, f"Only {c.name}'s moderators can do that.")


@router.patch("/communities/{slug}")
def edit_community(request: HttpRequest, slug: str, payload: CommunityEdit) -> dict[str, Any]:
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    if payload.description is not None:
        c.description = payload.description.strip()[:300]
    if payload.about is not None:
        c.about = payload.about.strip()[:5000]
    if payload.rules is not None:
        c.community_rules = _rules(payload.rules)
    if payload.topic is not None:
        c.topic = payload.topic
    if payload.restricted is not None:
        c.restricted = payload.restricted
    c.save()
    return community(request, slug)


@router.post("/communities/{slug}/membership")
def join(request: HttpRequest, slug: str) -> dict[str, Any]:
    c = _community(request.user, slug)
    CommunityMember.objects.get_or_create(community=c, user=request.user)
    return _community_json(c, request.user)


@router.delete("/communities/{slug}/membership")
def leave(request: HttpRequest, slug: str) -> dict[str, Any]:
    c = _community(request.user, slug)
    m = CommunityMember.objects.filter(community=c, user=request.user).first()
    if (
        m
        and m.role == Role.OWNER
        and not CommunityMember.objects.filter(community=c, role__in=[Role.MODERATOR, Role.OWNER])
        .exclude(user=request.user)
        .exists()
    ):
        raise HttpError(409, "Make someone else a moderator before you leave the community "
                        "you started.")  # fmt: skip
    if m:
        m.delete()
    return _community_json(c, request.user)


class ModeratorIn(Schema):
    user_id: UUID


@router.post("/communities/{slug}/moderators")
def add_moderator(request: HttpRequest, slug: str, payload: ModeratorIn) -> dict[str, Any]:
    """Moderators choose more moderators from among the members."""
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    m = CommunityMember.objects.filter(community=c, user_id=payload.user_id).first()
    if m is None:
        raise HttpError(422, "Only members of the community can be made moderators.")
    if m.role == Role.MEMBER:
        m.role = Role.MODERATOR
        m.save(update_fields=["role", "updated_at"])
    _log(request.user, "add_moderator", "user", payload.user_id, "Made a moderator", c)
    return community(request, slug)


@router.delete("/communities/{slug}/moderators/{user_id}")
def remove_moderator(request: HttpRequest, slug: str, user_id: UUID) -> dict[str, Any]:
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    m = get_object_or_404(CommunityMember, community=c, user_id=user_id)
    if m.role == Role.OWNER and not is_moderator(request.user):
        raise HttpError(403, "The founder can only be removed by the site's moderators.")
    m.role = Role.MEMBER
    m.save(update_fields=["role", "updated_at"])
    _log(request.user, "remove_moderator", "user", user_id, "No longer a moderator", c)
    return community(request, slug)


@router.get("/communities/{slug}/members")
def members(request: HttpRequest, slug: str, q: str = "") -> list[dict[str, Any]]:
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    qs = CommunityMember.objects.filter(community=c).select_related("user")
    if q:
        qs = qs.filter(user__display_name__icontains=q)
    return [{"id": str(m.user_id), "name": public_name(m.user), "role": m.role,
             "joined": m.created_at.isoformat()} for m in qs[:200]]  # fmt: skip


class FlairIn(Schema):
    name: str
    colour: str = "green"


@router.post("/communities/{slug}/flairs", response={201: dict})
def add_flair(request: HttpRequest, slug: str, payload: FlairIn):
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    if payload.colour not in FLAIR_COLOURS:
        raise HttpError(422, f"Choose a colour: {', '.join(FLAIR_COLOURS)}.")
    if c.flairs.count() >= 30:
        raise HttpError(422, "A community can have up to 30 flairs.")
    f = Flair.objects.create(community=c, name=_clean(payload.name, 40, "flair"),
                             colour=payload.colour)  # fmt: skip
    return Status(201, {"id": str(f.id), "name": f.name, "colour": f.colour})


@router.delete("/communities/{slug}/flairs/{flair_id}", response={204: None})
def remove_flair(request: HttpRequest, slug: str, flair_id: UUID):
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    get_object_or_404(Flair, pk=flair_id, community=c).delete()
    return Status(204, None)


class BanIn(Schema):
    user_id: UUID
    reason: str
    days: int | None = None


@router.get("/communities/{slug}/bans")
def bans(request: HttpRequest, slug: str) -> list[dict[str, Any]]:
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    return [{"user_id": str(b.user_id), "name": public_name(b.user), "reason": b.reason,
             "until": b.until.isoformat() if b.until else None}
            for b in c.bans.select_related("user").order_by("-created_at") if b.active]  # fmt: skip


@router.post("/communities/{slug}/bans", response={201: dict})
def ban(request: HttpRequest, slug: str, payload: BanIn):
    """Stop someone posting in this community (they can still read it)."""
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    if payload.user_id == request.user.id:
        raise HttpError(422, "You can't ban yourself.")
    if CommunityMember.objects.filter(
        community=c, user_id=payload.user_id, role=Role.OWNER
    ).exists() and not is_moderator(request.user):
        raise HttpError(403, "The founder can only be banned by the site's moderators.")
    if payload.days is not None and not 1 <= payload.days <= 3650:
        raise HttpError(422, "Ban for between 1 and 3,650 days, or leave it empty.")
    reason = _clean(payload.reason, 300, "reason")
    until = timezone.now() + timedelta(days=payload.days) if payload.days else None
    other = get_object_or_404(User, pk=payload.user_id)
    CommunityBan.objects.create(community=c, user=other, reason=reason, until=until,
                                by=request.user)  # fmt: skip
    CommunityMember.objects.filter(community=c, user=other).exclude(role=Role.OWNER).update(
        role=Role.MEMBER
    )
    _log(request.user, f"ban_{payload.days or 'open'}", "user", other.id, reason, c)
    return Status(201, {"user_id": str(other.id), "until": until.isoformat() if until else None})


@router.delete("/communities/{slug}/bans/{user_id}", response={204: None})
def unban(request: HttpRequest, slug: str, user_id: UUID):
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    CommunityBan.objects.filter(community=c, user_id=user_id).update(until=timezone.now())
    _log(request.user, "unban", "user", user_id, "Ban lifted", c)
    return Status(204, None)


def _log(user, action: str, kind: str, object_id, reason: str, c: Category | None) -> None:
    ModerationAction.objects.create(
        moderator=user,
        action=action,
        kind=kind,
        object_id=str(object_id),
        reason=reason[:300],
        community=c,
    )


# --- Posts -----------------------------------------------------------------------------


@router.get("/feed")
def feed(request: HttpRequest, scope: Literal["mine", "all"] = "mine", sort: Sort = "hot",
         t: Span = "week", page: int = 1) -> dict[str, Any]:  # fmt: skip
    """Posts from the communities you've joined (or everything, if you haven't joined any)."""
    qs = _visible_posts(request.user)
    joined = CommunityMember.objects.filter(user=request.user).values("community_id")
    if scope == "mine" and CommunityMember.objects.filter(user=request.user).exists():
        qs = qs.filter(category_id__in=joined)
    else:
        scope = "all"
    return {"scope": scope, **_posts_page(request.user, _sorted(qs, sort, t), page)}


@router.get("/communities/{slug}/posts")
def community_posts(request: HttpRequest, slug: str, sort: Sort = "hot", t: Span = "week",
                    flair: UUID | None = None, page: int = 1) -> dict[str, Any]:  # fmt: skip
    c = _community(request.user, slug)
    qs = _visible_posts(request.user).filter(category=c)
    if flair:
        qs = qs.filter(flair_id=flair)
    return _posts_page(request.user, _sorted(qs, sort, t, pinned_first=True), page)


class NewPostIn(Schema):
    title: str
    kind: Literal["text", "link", "image", "video"] = "text"
    body: str = ""
    link_url: str = ""
    media_file_id: UUID | None = None
    media_rights: Literal["own", "permission", "public_domain", ""] = ""
    media_credit: str = ""
    flair_id: UUID | None = None


def _check_media(user, payload: NewPostIn) -> FileAsset | None:
    if payload.kind not in ("image", "video"):
        return None
    if payload.media_file_id is None:
        raise HttpError(422, "Add the picture." if payload.kind == "image" else "Add the video.")
    f = get_object_or_404(FileAsset, pk=payload.media_file_id, project__owner=user)
    if f.kind != payload.kind:
        raise HttpError(
            422, f"That file isn't a {'picture' if payload.kind == 'image' else 'video'}."
        )
    if not payload.media_rights:
        raise HttpError(422, "Say whose it is: yours, with permission, or public domain.")
    if payload.media_rights != "own" and not payload.media_credit.strip():
        raise HttpError(422, "Add a credit: who made it, and where it's from.")
    return f


@router.post("/communities/{slug}/posts", response={201: dict})
def new_post(request: HttpRequest, slug: str, payload: NewPostIn):
    return make_post(request.user, slug, payload)


def make_post(user, slug: str, payload: NewPostIn, own_link: bool = False):
    """Start a post. `own_link` is for links ArchiveHub made itself (a shared homepage post),
    which skip the check for outside addresses; every community rule still applies."""
    c = _community(user, slug)
    _require_can_post_in(user, c)
    title = _clean(payload.title, 200, "title")
    body = (payload.body or "").strip()
    if len(body) > MAX_BODY:
        raise HttpError(422, f"The post is too long (at most {MAX_BODY:,} characters).")
    if payload.kind == "text" and not body:
        raise HttpError(422, "The post can't be empty.")
    link = payload.link_url.strip()
    outside = re.match(r"^https?://[^\s<>\"']+\.[^\s<>\"']+$", link)
    if payload.kind == "link" and not own_link and not outside:
        raise HttpError(422, "Give the link's full address, starting https://")
    media = _check_media(user, payload)
    flair = None
    if payload.flair_id:
        flair = get_object_or_404(Flair, pk=payload.flair_id, community=c)
    with transaction.atomic():
        t = Thread.objects.create(
            category=c, author=user, title=title, kind=payload.kind,
            link_url=link if payload.kind == "link" else "", media=media,
            media_rights=payload.media_rights if media else "",
            media_credit=payload.media_credit.strip()[:300] if media else "", flair=flair,
        )  # fmt: skip
        opening = ForumPost.objects.create(thread=t, author=user, body=body)
        CommunityMember.objects.get_or_create(community=c, user=user)
    return Status(201, _post_json(t, user, opening=opening))


def _tree(user, t: Thread, sort: str, moderator: bool, opening_id) -> list[dict[str, Any]]:
    blocked = _blocked_ids(user)
    rows = list(t.posts.exclude(pk=opening_id).select_related("author"))
    votes = _my_votes(user, "post", [p.id for p in rows])
    children: dict[Any, list] = {}
    for p in rows:
        children.setdefault(p.parent_id, []).append(p)
    key = {
        "top": lambda p: (-p.score, p.created_at),
        "new": lambda p: -p.created_at.timestamp(),
        "old": lambda p: p.created_at,
    }.get(sort, lambda p: (-p.score, -p.created_at.timestamp()))

    def node(p: ForumPost, depth: int) -> dict[str, Any]:
        from_blocked = p.author_id in blocked
        show = (not p.hidden or moderator) and not from_blocked
        return {
            "id": str(p.id), "parent_id": str(p.parent_id) if p.parent_id else None,
            "author": public_name(p.author), "author_id": str(p.author_id) if p.author_id else None,
            "mine": p.author_id == user.id, "is_op": p.author_id == t.author_id,
            "body": p.body if show else "", "hidden": p.hidden,
            "hidden_note": (p.hidden_reason or "Hidden by a moderator.") if p.hidden else "",
            "from_blocked": from_blocked, "edited": p.edited_at is not None,
            "score": p.score, "vote": votes.get(str(p.id), 0), "depth": depth,
            "created_at": p.created_at.isoformat(),
            "replies": [node(c, depth + 1) for c in sorted(children.get(p.id, []), key=key)],
        }  # fmt: skip

    top_level = [p for p in children.get(None, [])]
    return [node(p, 0) for p in sorted(top_level, key=key)]


@router.get("/posts/{post_id}")
def get_post(request: HttpRequest, post_id: UUID,
             sort: Literal["best", "top", "new", "old"] = "best") -> dict[str, Any]:  # fmt: skip
    t = get_object_or_404(_visible_posts(request.user), pk=post_id)
    opening = t.posts.order_by("created_at").first()
    vote = _my_votes(request.user, "thread", [t.id]).get(str(t.id), 0)
    saved = SavedPost.objects.filter(user=request.user, thread=t).exists()
    mod = can_moderate(request.user, t.category)
    return {
        **_post_json(t, request.user, vote, saved, opening=opening),
        "community_detail": _community_json(t.category, request.user),
        "can_moderate": mod,
        "can_comment": not t.locked and not t.hidden and not _ban(request.user, t.category),
        "comment_list": _tree(request.user, t, sort, mod, opening.id if opening else None),
    }


class PostEditIn(Schema):
    body: str | None = None
    flair_id: UUID | None = None
    clear_flair: bool = False


@router.patch("/posts/{post_id}")
def edit_post(request: HttpRequest, post_id: UUID, payload: PostEditIn) -> dict[str, Any]:
    t = get_object_or_404(_visible_posts(request.user), pk=post_id)
    mod = can_moderate(request.user, t.category)
    if t.author_id != request.user.id and not mod:
        raise HttpError(403, "Only the author can change this post.")
    if payload.body is not None:
        if t.author_id != request.user.id:
            raise HttpError(403, "Only the author can change the words.")
        opening = t.posts.order_by("created_at").first()
        if t.kind == "text" and not payload.body.strip():
            raise HttpError(422, "The post can't be empty.")
        opening.body = payload.body.strip()[:MAX_BODY]
        opening.edited_at = timezone.now()
        opening.save(update_fields=["body", "edited_at", "updated_at"])
    if payload.flair_id:
        t.flair = get_object_or_404(Flair, pk=payload.flair_id, community=t.category)
    elif payload.clear_flair:
        t.flair = None
    t.save()
    return get_post(request, post_id)


@router.delete("/posts/{post_id}", response={204: None})
def withdraw(request: HttpRequest, post_id: UUID):
    """The author takes their post down; the comments stay, under "Removed by its author"."""
    t = get_object_or_404(Thread, pk=post_id, author=request.user)
    t.hidden, t.hidden_reason = True, "Removed by its author."
    t.save(update_fields=["hidden", "hidden_reason", "updated_at"])
    t.posts.order_by("created_at").filter(pk=t.posts.order_by("created_at").first().pk).update(
        body="", hidden=True, hidden_reason="Removed by its author."
    )
    return Status(204, None)


class CommentIn(Schema):
    body: str
    parent_id: UUID | None = None


@router.post("/posts/{post_id}/comments", response={201: dict})
def comment(request: HttpRequest, post_id: UUID, payload: CommentIn):
    t = get_object_or_404(_visible_posts(request.user), pk=post_id)
    if t.locked or t.hidden:
        raise HttpError(409, "This post is closed to new comments.")
    _require_can_post(request.user)
    b = _ban(request.user, t.category)
    if b:
        raise HttpError(403, f"You can't comment in {t.category.name}: {b.reason}")
    parent = None
    if payload.parent_id:
        parent = get_object_or_404(ForumPost, pk=payload.parent_id, thread=t)
        if (
            parent.author_id in _blocked_ids(request.user)
            or Block.objects.filter(blocker=parent.author_id, blocked=request.user).exists()
        ):
            raise HttpError(403, "You can't reply to that person.")
    p = ForumPost.objects.create(thread=t, author=request.user, parent=parent,
                                 body=_clean(payload.body, MAX_BODY, "comment"))  # fmt: skip
    Thread.objects.filter(pk=t.pk).update(last_post_at=p.created_at,
                                          comment_count=F("comment_count") + 1)  # fmt: skip
    return Status(201, {"id": str(p.id), "parent_id": str(parent.id) if parent else None,
                        "author": public_name(p.author), "body": p.body, "score": 0, "vote": 0,
                        "mine": True, "is_op": p.author_id == t.author_id, "replies": [],
                        "hidden": False, "created_at": p.created_at.isoformat()})  # fmt: skip


class VoteIn(Schema):
    kind: Literal["thread", "post"]
    id: UUID
    value: Literal[-1, 0, 1]


@router.post("/votes")
def vote(request: HttpRequest, payload: VoteIn) -> dict[str, Any]:
    """One vote per person per post or comment; voting again changes it, 0 removes it."""
    if payload.kind == "thread":
        obj = get_object_or_404(_visible_posts(request.user), pk=payload.id)
        model = Thread
    else:
        obj = get_object_or_404(ForumPost, pk=payload.id,
                                thread__in=_visible_posts(request.user))  # fmt: skip
        model = ForumPost
    if obj.author_id == request.user.id:
        raise HttpError(422, "You can't vote on your own post.")
    with transaction.atomic():
        old = Vote.objects.filter(user=request.user, kind=payload.kind, object_id=obj.pk).first()
        change = payload.value - (old.value if old else 0)
        if payload.value == 0 and old:
            old.delete()
        elif old:
            old.value = payload.value
            old.save(update_fields=["value", "updated_at"])
        elif payload.value:
            Vote.objects.create(user=request.user, kind=payload.kind, object_id=obj.pk,
                                value=payload.value)  # fmt: skip
        if change:
            model.objects.filter(pk=obj.pk).update(score=F("score") + change)
    obj.refresh_from_db(fields=["score"])
    return {"id": str(obj.pk), "score": obj.score, "vote": payload.value}


@router.post("/posts/{post_id}/save")
def save(request: HttpRequest, post_id: UUID) -> dict[str, bool]:
    t = get_object_or_404(_visible_posts(request.user), pk=post_id)
    SavedPost.objects.get_or_create(user=request.user, thread=t)
    return {"saved": True}


@router.delete("/posts/{post_id}/save")
def unsave(request: HttpRequest, post_id: UUID) -> dict[str, bool]:
    SavedPost.objects.filter(user=request.user, thread_id=post_id).delete()
    return {"saved": False}


@router.get("/saved")
def saved(request: HttpRequest, page: int = 1) -> dict[str, Any]:
    ids = SavedPost.objects.filter(user=request.user).values("thread_id")
    qs = _visible_posts(request.user).filter(pk__in=ids).order_by("-created_at")
    return _posts_page(request.user, list(qs[:500]), page)


@router.get("/replies")
def replies(request: HttpRequest) -> list[dict[str, Any]]:
    """Comments on your posts and replies to your comments, newest first."""
    visible = _visible_posts(request.user)
    blocked = _blocked_ids(request.user)
    qs = (
        ForumPost.objects.filter(thread__in=visible, hidden=False)
        .filter(
            Q(parent__author=request.user) | Q(parent__isnull=True, thread__author=request.user)
        )  # fmt: skip
        .exclude(author=request.user)
        .exclude(author__in=blocked)
        .select_related("thread", "author")
        .order_by("-created_at")
    )
    out = []
    for p in qs[:100]:
        if p.thread.posts.order_by("created_at").values_list("pk", flat=True).first() == p.pk:
            continue  # a post's own words aren't a reply
        out.append({"id": str(p.id), "post_id": str(p.thread_id), "post_title": p.thread.title,
                    "author": public_name(p.author), "body": p.body[:300],
                    "to_comment": p.parent_id is not None,
                    "created_at": p.created_at.isoformat()})  # fmt: skip
    return out[:50]


@router.get("/people/{user_id}/forum")
def person(request: HttpRequest, user_id: UUID) -> dict[str, Any]:
    """Someone's public forum profile: their name, points and recent posts."""
    other = get_object_or_404(User, pk=user_id)
    visible = _visible_posts(request.user).filter(author=other, hidden=False)
    comment_points = ForumPost.objects.filter(author=other, hidden=False).aggregate(
        s=Sum("score"))["s"] or 0  # fmt: skip
    post_points = (
        Thread.objects.filter(author=other, hidden=False).aggregate(s=Sum("score"))["s"] or 0
    )
    return {
        "id": str(other.id), "name": public_name(other),
        "points": comment_points + post_points, "blocked": other.id in _blocked_ids(request.user),
        "posts": _posts_page(request.user, list(visible.order_by("-created_at")[:25]), 1)["posts"],
        "me": other.id == request.user.id,
    }  # fmt: skip


# --- Community moderation --------------------------------------------------------------


class ModIn(Schema):
    action: Literal["hide", "restore", "lock", "unlock", "pin", "unpin"]
    reason: str


@router.post("/communities/{slug}/moderate/{kind}/{object_id}")
def moderate(request: HttpRequest, slug: str, kind: Literal["thread", "post"],
             object_id: UUID, payload: ModIn) -> dict[str, Any]:  # fmt: skip
    """A community's moderators act on posts and comments in their community."""
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    reason = _clean(payload.reason, 300, "reason")
    if kind == "thread":
        obj = get_object_or_404(Thread, pk=object_id, category=c)
    else:
        obj = get_object_or_404(ForumPost, pk=object_id, thread__category=c)
    a = payload.action
    if a in ("lock", "unlock", "pin", "unpin"):
        if kind != "thread":
            raise HttpError(422, "Only posts can be locked or pinned.")
        if a in ("pin", "unpin"):
            if a == "pin" and Thread.objects.filter(category=c, pinned=True).count() >= 3:
                raise HttpError(422, "Up to 3 posts can be pinned. Unpin one first.")
            obj.pinned = a == "pin"
        else:
            obj.locked = a == "lock"
    else:
        hide = a == "hide"
        obj.hidden, obj.hidden_reason = hide, f"Hidden by a moderator: {reason}" if hide else ""
    obj.save()
    _log(request.user, a, kind, object_id, reason, c)
    Report.objects.filter(kind=kind, object_id=object_id, status=ReportStatus.OPEN).update(
        status=ReportStatus.ACTIONED, handled_by=request.user, handled_at=timezone.now(),
        outcome=f"{a}: {reason}",
    )  # fmt: skip
    return {"kind": kind, "object_id": str(object_id), "action": a}


@router.get("/communities/{slug}/reports")
def community_reports(request: HttpRequest, slug: str) -> list[dict[str, Any]]:
    """Open reports about posts and comments in this community, for its moderators."""
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    threads = {str(i) for i in Thread.objects.filter(category=c).values_list("id", flat=True)}
    posts = {
        str(i) for i in ForumPost.objects.filter(thread__category=c).values_list("id", flat=True)
    }
    out = []
    for r in Report.objects.filter(status=ReportStatus.OPEN, kind__in=["thread", "post"]):
        oid = str(r.object_id)
        if (r.kind == "thread" and oid in threads) or (r.kind == "post" and oid in posts):
            if r.kind == "thread":
                t = Thread.objects.get(pk=oid)
                text, post_id = t.title, oid
            else:
                p = ForumPost.objects.select_related("thread").get(pk=oid)
                text, post_id = p.body[:500], str(p.thread_id)
            out.append({"id": str(r.id), "kind": r.kind, "object_id": oid, "post_id": post_id,
                        "reason": r.get_reason_display(), "detail": r.detail, "text": text,
                        "created_at": r.created_at.isoformat()})  # fmt: skip
    return out


class DismissIn(Schema):
    reason: str


@router.post("/communities/{slug}/reports/{report_id}/dismiss")
def dismiss_report(request: HttpRequest, slug: str, report_id: UUID, payload: DismissIn):
    """A community moderator decides a report breaks no rule. It stays in the log."""
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    reason = _clean(payload.reason, 300, "reason")
    ids = {str(r["id"]) for r in community_reports(request, slug)}
    if str(report_id) not in ids:
        raise HttpError(404, "Not found.")
    r = Report.objects.get(pk=report_id)
    r.status, r.handled_by, r.handled_at = ReportStatus.DISMISSED, request.user, timezone.now()
    r.outcome = f"dismissed: {reason}"
    r.save()
    _log(request.user, "dismiss", r.kind, r.object_id, reason, c)
    return {"id": str(r.id), "status": r.status}


@router.get("/communities/{slug}/log")
def community_log(request: HttpRequest, slug: str) -> list[dict[str, Any]]:
    c = _community(request.user, slug)
    _require_mod(request.user, c)
    return [
        {
            "at": a.created_at.isoformat(),
            "moderator": public_name(a.moderator),
            "action": a.action,
            "kind": a.kind,
            "object_id": a.object_id,
            "reason": a.reason,
        }
        for a in ModerationAction.objects.filter(community=c).select_related("moderator")[:200]
    ]


# --- Pictures and videos ---------------------------------------------------------------


VIDEO_TYPES = {".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
               ".m4v": "video/mp4"}  # fmt: skip


@router.get("/forum-media/{post_id}", response=None)
def media(request: HttpRequest, post_id: UUID) -> HttpResponse:
    """A post's picture (the preview copy, with camera data removed) or video, for people
    who can see the post."""
    t = get_object_or_404(_visible_posts(request.user), pk=post_id, media__isnull=False)
    if t.hidden and not can_moderate(request.user, t.category):
        raise HttpError(404, "Not found.")
    f = t.media
    if f.kind == "image":
        d = Derivative.objects.filter(file=f, kind="thumbnail").first()
        if d is None or not d.file_data:
            raise HttpError(404, "The picture is still being prepared.")
        response = HttpResponse(bytes(d.file_data), content_type="image/jpeg")
    else:
        ext = "." + f.name.rsplit(".", 1)[-1].lower() if "." in f.name else ""
        kind = VIDEO_TYPES.get(ext, "application/octet-stream")
        response = FileResponse(f.original.open("rb"), content_type=kind)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, max-age=600"
    return response
