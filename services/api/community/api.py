"""Forums, reports, blocks and moderation (SPEC §3.4, ADR-051).

People appear by the public name they chose when accepting the rules; email addresses
are never shown. Hidden posts keep their place with a note, so threads still make sense,
and their text is only shown to moderators.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Literal
from uuid import UUID

from django.conf import settings
from django.db.models import Count, Q
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from accounts.models import User
from core.models import audit

from .models import (
    FORUM_RULES,
    Block,
    Category,
    ForumMembership,
    ForumPost,
    ModerationAction,
    Report,
    ReportKind,
    ReportReason,
    ReportStatus,
    Thread,
    is_moderator,
)

router = Router()

MAX_TITLE = 200
MAX_BODY = 10_000
PAGE = 30


def public_name(user) -> str:
    if user is None:
        return "Former member"
    return user.display_name or "ArchiveHub member"


def _membership(user) -> ForumMembership:
    m, _ = ForumMembership.objects.get_or_create(user=user)
    return m


def _blocked_ids(user) -> set:
    return set(Block.objects.filter(blocker=user).values_list("blocked_id", flat=True))


def _require_can_post(user) -> None:
    m = _membership(user)
    if m.rules_accepted_at is None:
        raise HttpError(403, "Read and accept the forum rules before posting.")
    if m.suspended:
        local = timezone.localtime(m.suspended_until)
        until = f"{local.day} {local:%B %Y}"
        raise HttpError(403, f"Your forum posting is paused until {until}: {m.suspension_reason}")
    since = timezone.now() - timedelta(days=1)
    today = ForumPost.objects.filter(author=user, created_at__gte=since).count()
    if today >= settings.FORUM_POSTS_PER_DAY:
        raise HttpError(429, "That's the most posts allowed in a day. Try again tomorrow.")


def _clean(text: str, limit: int, what: str) -> str:
    text = (text or "").strip()
    if not text:
        raise HttpError(422, f"The {what} can't be empty.")
    if len(text) > limit:
        raise HttpError(422, f"The {what} is too long (at most {limit:,} characters).")
    return text


def _post_json(p: ForumPost, viewer, blocked: set, moderator: bool) -> dict[str, Any]:
    from_blocked = p.author_id in blocked
    show_text = (not p.hidden or moderator) and not from_blocked
    return {
        "id": str(p.id),
        "author": public_name(p.author),
        "author_id": str(p.author_id) if p.author_id else None,
        "mine": p.author_id == viewer.id,
        "body": p.body if show_text else "",
        "hidden": p.hidden,
        "hidden_note": (p.hidden_reason or "Hidden by a moderator.") if p.hidden else "",
        "from_blocked": from_blocked,
        "edited": p.edited_at is not None,
        "created_at": p.created_at.isoformat(),
    }


def _thread_json(t: Thread, extra: dict | None = None) -> dict[str, Any]:
    return {
        "id": str(t.id),
        "title": t.title if not t.hidden else "Hidden thread",
        "category": t.category.slug,
        "category_name": t.category.name,
        "author": public_name(t.author),
        "author_id": str(t.author_id) if t.author_id else None,
        "locked": t.locked,
        "hidden": t.hidden,
        "last_post_at": t.last_post_at.isoformat(),
        "created_at": t.created_at.isoformat(),
        **(extra or {}),
    }


def _visible_threads(user):
    qs = Thread.objects.select_related("category", "author")
    if is_moderator(user):
        return qs
    qs = qs.filter(hidden=False, category__hidden=False)
    return qs.exclude(author__in=_blocked_ids(user))


# --- Forums ----------------------------------------------------------------------------


class RulesIn(Schema):
    public_name: str
    accept: bool


@router.get("/forums")
def forums(request: HttpRequest) -> dict[str, Any]:
    m = _membership(request.user)
    counts = dict(
        Thread.objects.filter(hidden=False)
        .values_list("category_id")
        .annotate(n=Count("id"))
        .values_list("category_id", "n")
    )
    return {
        "rules": FORUM_RULES,
        "rules_accepted": m.rules_accepted_at is not None,
        "public_name": request.user.display_name,
        "suspended_until": m.suspended_until.isoformat() if m.suspended else None,
        "moderator": is_moderator(request.user),
        "categories": [
            {
                "slug": c.slug,
                "name": c.name,
                "description": c.description,
                "threads": counts.get(c.id, 0),
            }  # fmt: skip
            for c in Category.objects.all()
        ],
    }


@router.post("/forums/rules")
def accept_rules(request: HttpRequest, payload: RulesIn) -> dict[str, Any]:
    if not payload.accept:
        raise HttpError(422, "Tick to accept the rules.")
    name = " ".join(payload.public_name.split())[:60]
    if len(name) < 2:
        raise HttpError(422, "Choose a public name of at least two characters.")
    if "@" in name:
        raise HttpError(422, "Don't use an email address as your public name.")
    request.user.display_name = name
    request.user.save(update_fields=["display_name"])
    m = _membership(request.user)
    m.rules_accepted_at = timezone.now()
    m.save(update_fields=["rules_accepted_at", "updated_at"])
    return {"rules_accepted": True, "public_name": name}


@router.get("/forums/{slug}")
def category_threads(request: HttpRequest, slug: str, page: int = 1) -> dict[str, Any]:
    category = get_object_or_404(Category, slug=slug)
    qs = (
        _visible_threads(request.user)
        .filter(category=category)
        .annotate(replies=Count("posts", filter=Q(posts__hidden=False)))
    )
    page = max(page, 1)
    rows = list(qs[(page - 1) * PAGE : page * PAGE + 1])
    return {
        "category": {
            "slug": category.slug,
            "name": category.name,
            "description": category.description,
        },  # fmt: skip
        "threads": [_thread_json(t, {"posts": t.replies}) for t in rows[:PAGE]],
        "next_page": page + 1 if len(rows) > PAGE else None,
    }


class ThreadIn(Schema):
    title: str
    body: str


class PostIn(Schema):
    body: str


@router.post("/forums/{slug}/threads", response={201: dict})
def start_thread(request: HttpRequest, slug: str, payload: ThreadIn):
    category = get_object_or_404(Category, slug=slug)
    _require_can_post(request.user)
    title = _clean(payload.title, MAX_TITLE, "title")
    body = _clean(payload.body, MAX_BODY, "post")
    thread = Thread.objects.create(category=category, author=request.user, title=title)
    ForumPost.objects.create(thread=thread, author=request.user, body=body)
    return Status(201, _thread_json(thread))


@router.get("/threads/{thread_id}")
def get_thread(request: HttpRequest, thread_id: UUID) -> dict[str, Any]:
    thread = get_object_or_404(_visible_threads(request.user), pk=thread_id)
    moderator = is_moderator(request.user)
    blocked = _blocked_ids(request.user)
    posts = thread.posts.select_related("author")
    return {
        **_thread_json(thread),
        "posts": [_post_json(p, request.user, blocked, moderator) for p in posts],
        "can_reply": not thread.locked and not thread.hidden,
    }


@router.post("/threads/{thread_id}/posts", response={201: dict})
def reply(request: HttpRequest, thread_id: UUID, payload: PostIn):
    thread = get_object_or_404(_visible_threads(request.user), pk=thread_id)
    if thread.locked or thread.hidden:
        raise HttpError(409, "This thread is closed to new replies.")
    _require_can_post(request.user)
    post = ForumPost.objects.create(
        thread=thread, author=request.user, body=_clean(payload.body, MAX_BODY, "post")
    )
    thread.last_post_at = post.created_at
    thread.comment_count += 1
    thread.save(update_fields=["last_post_at", "comment_count", "updated_at"])
    return Status(201, _post_json(post, request.user, set(), False))


@router.patch("/forum-posts/{post_id}")
def edit_post(request: HttpRequest, post_id: UUID, payload: PostIn) -> dict[str, Any]:
    post = get_object_or_404(ForumPost, pk=post_id, author=request.user)
    if post.hidden:
        raise HttpError(409, "A hidden post can't be edited.")
    post.body = _clean(payload.body, MAX_BODY, "post")
    post.edited_at = timezone.now()
    post.save(update_fields=["body", "edited_at", "updated_at"])
    return _post_json(post, request.user, set(), False)


@router.delete("/forum-posts/{post_id}", response={204: None})
def withdraw_post(request: HttpRequest, post_id: UUID):
    """The author takes a post down. Its place stays, so replies still make sense."""
    post = get_object_or_404(ForumPost, pk=post_id, author=request.user)
    post.body, post.hidden, post.hidden_reason = "", True, "Removed by its author."
    post.save(update_fields=["body", "hidden", "hidden_reason", "updated_at"])
    return Status(204, None)


# --- Blocks ----------------------------------------------------------------------------


@router.get("/blocks")
def list_blocks(request: HttpRequest) -> list[dict[str, Any]]:
    return [
        {"user_id": str(b.blocked_id), "name": public_name(b.blocked)}
        for b in Block.objects.filter(blocker=request.user).select_related("blocked")
    ]


@router.post("/blocks/{user_id}", response={201: dict})
def block(request: HttpRequest, user_id: UUID):
    other = get_object_or_404(User, pk=user_id)
    if other == request.user:
        raise HttpError(422, "You can't block yourself.")
    Block.objects.get_or_create(blocker=request.user, blocked=other)
    return Status(201, {"user_id": str(other.id), "name": public_name(other)})


@router.delete("/blocks/{user_id}", response={204: None})
def unblock(request: HttpRequest, user_id: UUID):
    Block.objects.filter(blocker=request.user, blocked_id=user_id).delete()
    return Status(204, None)


# --- Reports ---------------------------------------------------------------------------


class ReportIn(Schema):
    kind: Literal["thread", "post", "listing", "message"]
    object_id: UUID
    reason: Literal["living_person", "rights", "harassment", "spam", "misleading", "other"]
    detail: str = ""


def _reportable(user, kind: str, object_id) -> bool:
    """You can only report what you can see."""
    if kind == ReportKind.THREAD:
        return _visible_threads(user).filter(pk=object_id).exists()
    if kind == ReportKind.POST:
        return ForumPost.objects.filter(pk=object_id, thread__in=_visible_threads(user)).exists()
    if kind == ReportKind.LISTING:
        from directory.models import Listing, ListingStatus

        return Listing.objects.filter(pk=object_id, status=ListingStatus.LIVE).exists()
    if kind == ReportKind.MESSAGE:
        from directory.models import EnquiryMessage

        return EnquiryMessage.objects.filter(
            Q(enquiry__sender=user) | Q(enquiry__listing__owner=user), pk=object_id
        ).exists()
    return False


@router.post("/reports", response={201: dict})
def report(request: HttpRequest, payload: ReportIn):
    if not _reportable(request.user, payload.kind, payload.object_id):
        raise HttpError(404, "That item wasn't found.")
    existing = Report.objects.filter(
        reporter=request.user, kind=payload.kind, object_id=payload.object_id,
        status=ReportStatus.OPEN,
    ).first()  # fmt: skip
    r = existing or Report.objects.create(
        reporter=request.user, kind=payload.kind, object_id=payload.object_id,
        reason=payload.reason, detail=payload.detail.strip()[:2000],
    )  # fmt: skip
    return Status(201, {"id": str(r.id), "status": r.status,
                        "note": "Thanks. A moderator will look at it."})  # fmt: skip


# --- Moderation ------------------------------------------------------------------------


def _require_moderator(user) -> None:
    if not is_moderator(user):
        raise HttpError(403, "Only moderators can do that.")


def _target(kind: str, object_id):
    from directory.models import EnquiryMessage, Listing

    model = {"thread": Thread, "post": ForumPost, "listing": Listing,
             "message": EnquiryMessage}.get(kind)  # fmt: skip
    if model is None:
        raise HttpError(422, "Unknown kind.")
    return get_object_or_404(model, pk=object_id)


def _preview(kind: str, obj) -> dict[str, Any]:
    if kind == "thread":
        return {"title": obj.title, "author": public_name(obj.author),
                "author_id": str(obj.author_id) if obj.author_id else None,
                "link": f"/forums/threads/{obj.id}", "hidden": obj.hidden}  # fmt: skip
    if kind == "post":
        return {"title": obj.thread.title, "text": obj.body[:500],
                "author": public_name(obj.author),
                "author_id": str(obj.author_id) if obj.author_id else None,
                "link": f"/forums/threads/{obj.thread_id}#comment-{obj.id}",
                "hidden": obj.hidden}  # fmt: skip
    if kind == "listing":
        return {"title": obj.name, "text": obj.summary[:500], "author": public_name(obj.owner),
                "author_id": str(obj.owner_id), "link": f"/directory/{obj.id}",
                "hidden": obj.status == "hidden"}  # fmt: skip
    return {"title": f"Message in “{obj.enquiry.subject}”", "text": obj.body[:500],
            "author": public_name(obj.author),
            "author_id": str(obj.author_id) if obj.author_id else None, "link": "",
            "hidden": obj.hidden}  # fmt: skip


@router.get("/moderation/reports")
def moderation_queue(request: HttpRequest, status: str = "open") -> list[dict[str, Any]]:
    _require_moderator(request.user)
    out = []
    for r in Report.objects.filter(status=status)[:200]:
        try:
            item = _preview(r.kind, _target(r.kind, r.object_id))
        except Exception:
            item = {"title": "Item no longer exists", "link": "", "hidden": True}
        out.append({
            "id": str(r.id), "kind": r.kind, "object_id": str(r.object_id),
            "reason": ReportReason(r.reason).label, "detail": r.detail, "status": r.status,
            "outcome": r.outcome, "created_at": r.created_at.isoformat(), "item": item,
        })  # fmt: skip
    return out


class ModerateIn(Schema):
    action: Literal["hide", "restore", "lock", "unlock"]
    reason: str


def _apply(kind: str, obj, action: str, reason: str) -> None:
    if action in ("lock", "unlock"):
        if kind != "thread":
            raise HttpError(422, "Only threads can be locked.")
        obj.locked = action == "lock"
        obj.save(update_fields=["locked", "updated_at"])
        return
    hide = action == "hide"
    note = f"Hidden by a moderator: {reason}" if hide else ""
    if kind == "listing":
        obj.status = "hidden" if hide else "draft"  # the owner re-publishes after fixing it
        obj.hidden_reason = note
        obj.save(update_fields=["status", "hidden_reason", "updated_at"])
    elif kind == "message":
        obj.hidden = hide
        obj.save(update_fields=["hidden", "updated_at"])
    else:
        obj.hidden, obj.hidden_reason = hide, note
        obj.save(update_fields=["hidden", "hidden_reason", "updated_at"])


@router.post("/moderation/{kind}/{object_id}")
def moderate(request: HttpRequest, kind: str, object_id: UUID, payload: ModerateIn) -> dict:
    _require_moderator(request.user)
    reason = _clean(payload.reason, 300, "reason")
    obj = _target(kind, object_id)
    _apply(kind, obj, payload.action, reason)
    ModerationAction.objects.create(
        moderator=request.user, action=payload.action, kind=kind, object_id=str(object_id),
        reason=reason,
    )  # fmt: skip
    # Acting on an item settles its open reports.
    Report.objects.filter(kind=kind, object_id=object_id, status=ReportStatus.OPEN).update(
        status=ReportStatus.ACTIONED, handled_by=request.user, handled_at=timezone.now(),
        outcome=f"{payload.action}: {reason}",
    )  # fmt: skip
    return {"kind": kind, "object_id": str(object_id), "action": payload.action}


class DismissIn(Schema):
    reason: str


@router.post("/moderation/reports/{report_id}/dismiss")
def dismiss(request: HttpRequest, report_id: UUID, payload: DismissIn) -> dict:
    _require_moderator(request.user)
    r = get_object_or_404(Report, pk=report_id, status=ReportStatus.OPEN)
    reason = _clean(payload.reason, 300, "reason")
    r.status, r.handled_by, r.handled_at, r.outcome = (
        ReportStatus.DISMISSED, request.user, timezone.now(), reason,
    )  # fmt: skip
    r.save()
    ModerationAction.objects.create(
        moderator=request.user, action="dismiss_report", kind=r.kind,
        object_id=str(r.object_id), reason=reason,
    )  # fmt: skip
    return {"id": str(r.id), "status": r.status}


class SuspendIn(Schema):
    days: int
    reason: str


@router.post("/moderation/users/{user_id}/suspend")
def suspend(request: HttpRequest, user_id: UUID, payload: SuspendIn) -> dict:
    _require_moderator(request.user)
    other = get_object_or_404(User, pk=user_id)
    if not 1 <= payload.days <= 365:
        raise HttpError(422, "Pause for between 1 and 365 days.")
    reason = _clean(payload.reason, 300, "reason")
    m = _membership(other)
    m.suspended_until = timezone.now() + timedelta(days=payload.days)
    m.suspension_reason = reason
    m.save()
    ModerationAction.objects.create(
        moderator=request.user, action=f"suspend_{payload.days}d", kind="user",
        object_id=str(other.id), reason=reason,
    )  # fmt: skip
    audit(request.user, "forum.suspend", other, days=payload.days)
    return {"user_id": str(other.id), "suspended_until": m.suspended_until.isoformat()}


@router.get("/moderation/log")
def moderation_log(request: HttpRequest) -> list[dict[str, Any]]:
    _require_moderator(request.user)
    return [
        {
            "at": a.created_at.isoformat(),
            "moderator": public_name(a.moderator),
            "action": a.action,
            "kind": a.kind,
            "object_id": a.object_id,
            "reason": a.reason,
        }  # fmt: skip
        for a in ModerationAction.objects.select_related("moderator")[:200]
    ]
