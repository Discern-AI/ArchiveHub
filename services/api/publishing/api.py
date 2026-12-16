"""Your homepage and posts: write, check, approve and publish; import from WordPress;
export everything. Sharing elsewhere is in sharing/api.py."""

from __future__ import annotations

import io
import json
import re
import zipfile
from typing import Any, Literal
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from ninja import File, Router, Schema, Status
from ninja.errors import HttpError
from ninja.files import UploadedFile

from archive.models import FileAsset, FileKind
from core.models import audit
from projects.permissions import visible_projects

from . import layout as design
from .check import check_post
from .models import (
    Homepage,
    LayoutRevision,
    PageStatus,
    Post,
    PostImage,
    PostKind,
    PostRevision,
    Redirect,
)
from .render import plain_text
from .wordpress import _unique_slug, import_wxr

router = Router()
RESERVED = {"admin", "api", "static", "h", "www", "archivehub"}


def _home(request: HttpRequest) -> Homepage:
    h = Homepage.objects.filter(owner=request.user).first()
    if h is None:
        raise HttpError(404, "Set up your homepage first.")
    return h


def _home_json(h: Homepage) -> dict[str, Any]:
    return {"slug": h.slug, "title": h.title, "tagline": h.tagline, "about": h.about,
            "live": h.live, "listed": h.listed, "url": f"/h/{h.slug}/"}  # fmt: skip


def _post_json(p: Post, full: bool = False) -> dict[str, Any]:
    out = {
        "id": str(p.id), "kind": p.kind, "topic": p.topic, "in_feed": p.in_feed,
        "title": p.title, "slug": p.slug, "summary": p.summary,
        "status": p.status, "source": p.source, "published_at": p.published_at,
        "original_url": p.original_url, "first_published": p.first_published,
        "url": f"/h/{p.homepage.slug}/{p.slug}/", "updated_at": p.updated_at,
    }  # fmt: skip
    if full:
        out["body"] = p.body
        out["images"] = [
            {"id": str(i.id), "file_id": str(i.file_id), "file_name": i.file.name,
             "file_kind": i.file.kind,
             "caption": i.caption, "rights": i.rights, "credit": i.credit,
             "visibility": i.file.visibility}
            for i in p.images.select_related("file")
        ]  # fmt: skip
        out["approved_check"] = p.approved_check
    return out


@router.get("/home")
def get_home(request: HttpRequest) -> dict[str, Any] | None:
    h = Homepage.objects.filter(owner=request.user).first()
    return _home_json(h) if h else None


class HomeIn(Schema):
    slug: str
    title: str
    tagline: str = ""
    about: str = ""
    live: bool = False
    listed: bool = True


@router.put("/home")
def save_home(request: HttpRequest, payload: HomeIn) -> dict[str, Any]:
    slug = slugify(payload.slug)[:60]
    if len(slug) < 3 or slug in RESERVED:
        raise HttpError(422, "Choose a web address of at least 3 letters or numbers.")
    if Homepage.objects.filter(slug=slug).exclude(owner=request.user).exists():
        raise HttpError(409, "That web address is taken. Try another.")
    if not payload.title.strip():
        raise HttpError(422, "Give your homepage a title.")
    h, created = Homepage.objects.update_or_create(
        owner=request.user,
        defaults={"slug": slug, "title": payload.title.strip()[:200],
                  "tagline": payload.tagline.strip()[:300], "about": payload.about[:20000],
                  "live": payload.live, "listed": payload.listed},
    )  # fmt: skip
    if created or not h.layout:
        h.layout = design.default_layout(h.about)
        h.draft_layout = h.layout
        h.save(update_fields=["layout", "draft_layout"])
    return _home_json(h)


@router.get("/homepages")
def list_homepages(request: HttpRequest, q: str = "") -> list[dict[str, Any]]:
    """Homepages that are switched on and listed, for browsing.

    They're already public on the web; this only helps people find them. Each shows its
    title, tagline and how many posts it has published, never drafts.
    """
    from django.db.models import Count, Max, Q

    published = Q(posts__status=PageStatus.PUBLISHED)
    qs = Homepage.objects.filter(live=True, listed=True).annotate(
        published=Count("posts", filter=published),
        last=Max("posts__published_at", filter=published),
    )
    for word in q.split()[:6]:
        qs = qs.filter(Q(title__icontains=word) | Q(tagline__icontains=word)
                       | Q(about__icontains=word))  # fmt: skip
    # Those with something published first, most recently published first.
    rows = sorted(qs[:200], key=lambda h: (h.last is not None, h.last or h.updated_at),
                  reverse=True)  # fmt: skip
    return [{"slug": h.slug, "title": h.title, "tagline": h.tagline, "url": f"/h/{h.slug}/",
             "posts": h.published, "last_published": h.last, "mine": h.owner_id == request.user.id}
            for h in rows]  # fmt: skip


# Design -------------------------------------------------------------------------


def _design_json(h: Homepage) -> dict[str, Any]:
    return {
        "draft": h.draft_layout,
        "published": h.layout,
        "unpublished_changes": h.draft_layout != h.layout,
        "layout_published_at": h.layout_published_at,
        "catalogue": design.catalogue(),
        "theme_options": {k: list(v[2]) for k, v in design.THEME.items() if v[0] == "choice"},
        "history": [
            {
                "id": str(r.id),
                "note": r.note,
                "published": r.published,
                "by_chat": r.by_chat,
                "at": r.created_at,
            }
            for r in h.revisions.all()[:20]
        ],  # fmt: skip
        "preview_url": f"/h/{h.slug}/?preview=draft",
    }


def change_design(h: Homepage, ops: list[dict[str, Any]], by_chat: bool = False) -> list[str]:
    """Apply changes to the draft, all or none; keep the draft before them for undo."""
    draft, notes = h.draft_layout or design.default_layout(h.about), []
    for op in ops:
        draft, note = design.apply(draft, op)
        notes.append(note)
    LayoutRevision.objects.create(homepage=h, layout=h.draft_layout, note=" ".join(notes)[:300],
                                  by_chat=by_chat)  # fmt: skip
    h.draft_layout = draft
    h.save(update_fields=["draft_layout", "updated_at"])
    _trim(h)
    return notes


def _trim(h: Homepage, keep: int = 50) -> None:
    old = h.revisions.filter(published=False).values_list("id", flat=True)[keep:]
    LayoutRevision.objects.filter(id__in=list(old)).delete()


@router.get("/home/design")
def get_design(request: HttpRequest) -> dict[str, Any]:
    return _design_json(_home(request))


class DesignIn(Schema):
    layout: dict[str, Any]
    note: str = "Edited the design"


@router.put("/home/design")
def save_design(request: HttpRequest, payload: DesignIn) -> dict[str, Any]:
    """The editor saves the whole draft (after a drag, an edit or a new widget)."""
    h = _home(request)
    try:
        layout = design.validate(payload.layout)
    except design.LayoutError as exc:
        raise HttpError(422, str(exc)) from exc
    if layout != h.draft_layout:
        LayoutRevision.objects.create(homepage=h, layout=h.draft_layout, note=payload.note[:300])
        h.draft_layout = layout
        h.save(update_fields=["draft_layout", "updated_at"])
        _trim(h)
    return _design_json(h)


class ChangesIn(Schema):
    ops: list[dict[str, Any]]


@router.post("/home/design/changes")
def design_changes(request: HttpRequest, payload: ChangesIn) -> dict[str, Any]:
    h = _home(request)
    try:
        notes = change_design(h, payload.ops)
    except (design.LayoutError, TypeError, ValueError) as exc:
        raise HttpError(422, str(exc)) from exc
    return {**_design_json(h), "notes": notes}


@router.post("/home/design/publish")
def publish_design(request: HttpRequest) -> dict[str, Any]:
    h = _home(request)
    h.layout = h.draft_layout
    h.layout_published_at = timezone.now()
    h.save(update_fields=["layout", "layout_published_at", "updated_at"])
    LayoutRevision.objects.create(homepage=h, layout=h.layout, note="Published", published=True)
    audit(request.user, "home.design_publish", h)
    out = _design_json(h)
    if not h.live:
        out["note"] = "Saved as your design. Your homepage is switched off, so nobody sees it yet."
    return out


@router.post("/home/design/undo")
def undo_design(request: HttpRequest) -> dict[str, Any]:
    """Step the draft back one change."""
    h = _home(request)
    last = h.revisions.filter(published=False).first()
    if last is None:
        raise HttpError(409, "Nothing to undo.")
    h.draft_layout = last.layout
    h.save(update_fields=["draft_layout", "updated_at"])
    last.delete()
    return _design_json(h)


@router.post("/home/design/discard")
def discard_design(request: HttpRequest) -> dict[str, Any]:
    """Throw away draft changes: back to what's published."""
    h = _home(request)
    if h.draft_layout != h.layout:
        LayoutRevision.objects.create(homepage=h, layout=h.draft_layout, note="Discarded changes")
        h.draft_layout = h.layout
        h.save(update_fields=["draft_layout", "updated_at"])
    return _design_json(h)


@router.post("/home/uploads-project")
def uploads_project(request: HttpRequest) -> dict[str, str]:
    """Where pictures and videos made for the homepage are kept: a private Archive project
    of the user's own, made the first time it's needed."""
    from projects.models import Project

    _home(request)
    summary = "Pictures and videos for your homepage. Private until you publish them."
    p, _ = Project.objects.get_or_create(
        owner=request.user, title="Homepage uploads", defaults={"summary": summary}
    )
    return {"id": str(p.id)}


@router.get("/home/posts")
def list_posts(request: HttpRequest) -> list[dict[str, Any]]:
    return [_post_json(p) for p in _home(request).posts.all()]


class PostIn(Schema):
    title: str = ""
    summary: str = ""
    body: str = ""
    original_url: str = ""
    kind: Literal["note", "article", "photo", "video", "wiki"] | None = None
    topic: Literal["person", "family", "place", "period", "idea", "other", ""] | None = None
    in_feed: bool | None = None


def note_title(body: str) -> str:
    """Short posts don't need a title: the first words stand in for one."""
    words = plain_text(body)
    return (words[:60].rsplit(" ", 1)[0] + "…") if len(words) > 60 else (words or "Note")


def create_post_for(h: Homepage, payload: PostIn, user, by_chat: bool = False) -> Post:
    kind = payload.kind or PostKind.ARTICLE
    title = payload.title.strip()[:300] or (note_title(payload.body) if kind == "note" else "")
    from .models import Source

    return Post.objects.create(
        homepage=h, kind=kind, topic=(payload.topic or "") if kind == "wiki" else "",
        in_feed=True if payload.in_feed is None else payload.in_feed,
        title=title or "Untitled", slug=_unique_slug(h, title or kind),
        summary=payload.summary[:500], body=payload.body[:100000],
        source=Source.CHAT if by_chat else Source.WRITTEN,
    )  # fmt: skip


@router.post("/home/posts", response={201: dict})
def create_post(request: HttpRequest, payload: PostIn):
    """A new draft. Nothing is public until it's checked and approved."""
    p = create_post_for(_home(request), payload, request.user)
    return Status(201, _post_json(p, full=True))


def _post(request: HttpRequest, post_id: UUID) -> Post:
    return get_object_or_404(Post, pk=post_id, homepage__owner=request.user)


@router.get("/home/posts/{post_id}")
def get_post(request: HttpRequest, post_id: UUID) -> dict[str, Any]:
    return _post_json(_post(request, post_id), full=True)


@router.patch("/home/posts/{post_id}")
def edit_post(request: HttpRequest, post_id: UUID, payload: PostIn) -> dict[str, Any]:
    """Edits to a published post take it back to draft, so the change is checked too."""
    p = _post(request, post_id)
    if payload.kind:
        p.kind = payload.kind
    if payload.topic is not None:
        p.topic = payload.topic if p.kind == PostKind.WIKI else ""
    if payload.in_feed is not None:
        p.in_feed = payload.in_feed
    title = payload.title.strip()[:300] or (note_title(payload.body) if p.kind == "note" else "")
    title = title or p.title
    if (title, payload.body[:100000]) != (p.title, p.body) and (p.body or p.title != "Untitled"):
        PostRevision.objects.create(post=p, title=p.title, body=p.body, by=request.user)
    if title != p.title and p.published_at is None:
        # The address follows the title until it's first published, then stays put.
        p.slug = _unique_slug(p.homepage, title, exclude=p.pk)
    p.title = title
    p.summary = payload.summary[:500]
    p.body = payload.body[:100000]
    if payload.original_url and not payload.original_url.startswith(("http://", "https://")):
        raise HttpError(422, "The original's address should start with https://")
    p.original_url = payload.original_url
    if p.status == PageStatus.PUBLISHED:
        p.status = PageStatus.DRAFT
    p.save()
    return _post_json(p, full=True)


@router.delete("/home/posts/{post_id}", response={204: None})
def delete_post(request: HttpRequest, post_id: UUID):
    _post(request, post_id).delete()
    return Status(204, None)


class ImageIn(Schema):
    file_id: UUID
    caption: str = ""
    rights: Literal["own", "permission", "public_domain", "unclear"] = "unclear"
    credit: str = ""


@router.post("/home/posts/{post_id}/images", response={201: dict})
def attach_image(request: HttpRequest, post_id: UUID, payload: ImageIn):
    """Attach a picture from your Archive, saying whose it is."""
    p = _post(request, post_id)
    f = get_object_or_404(FileAsset, pk=payload.file_id, project__in=visible_projects(request.user))
    # A new upload's preview may still be being made; the check waits for it.
    if f.kind not in (FileKind.IMAGE, FileKind.VIDEO):
        raise HttpError(422, "Only pictures and videos can go in a post.")
    i, _ = PostImage.objects.update_or_create(
        post=p, file=f, defaults={"caption": payload.caption[:500], "rights": payload.rights,
                                  "credit": payload.credit[:300]},
    )  # fmt: skip
    if p.status == PageStatus.PUBLISHED:
        p.status = PageStatus.DRAFT
        p.save(update_fields=["status", "updated_at"])
    return Status(201, {"id": str(i.id), "markdown": f"![{i.caption or f.name}](image:{f.id})"})


@router.get("/home/posts/{post_id}/revisions")
def revisions(request: HttpRequest, post_id: UUID) -> list[dict[str, Any]]:
    return [{"id": str(r.id), "title": r.title, "body": r.body, "by_chat": r.by_chat,
             "at": r.created_at} for r in _post(request, post_id).revisions.all()[:50]]  # fmt: skip


@router.delete("/home/posts/{post_id}/images/{image_id}", response={204: None})
def detach_image(request: HttpRequest, post_id: UUID, image_id: UUID):
    get_object_or_404(PostImage, pk=image_id, post=_post(request, post_id)).delete()
    return Status(204, None)


@router.post("/home/posts/{post_id}/check")
def check(request: HttpRequest, post_id: UUID) -> dict[str, Any]:
    """What must be fixed, and what needs your confirmation, before publishing."""
    return check_post(_post(request, post_id), request.user)


class PublishIn(Schema):
    confirm_warnings: bool = False


@router.post("/home/posts/{post_id}/publish")
def publish(request: HttpRequest, post_id: UUID, payload: PublishIn) -> dict[str, Any]:
    """Publish after the check: blockers must be fixed; warnings must be confirmed."""
    p = _post(request, post_id)
    result = check_post(p, request.user)
    if not result["ok"]:
        raise HttpError(422, " ".join(b["text"] for b in result["blockers"]))
    if result["warnings"] and not payload.confirm_warnings:
        raise HttpError(409, " ".join(w["text"] for w in result["warnings"]))
    p.status = PageStatus.PUBLISHED
    p.published_at = p.published_at or timezone.now()
    p.approved_by = request.user
    p.approved_check = {**result, "approved_at": timezone.now().isoformat()}
    p.save()
    audit(request.user, "post.publish", p, warnings=len(result["warnings"]))
    out = _post_json(p, full=True)
    if not p.homepage.live:
        out["note"] = "Published, but your homepage isn't switched on yet, so nobody can see it."
    return out


@router.post("/home/posts/{post_id}/unpublish")
def unpublish(request: HttpRequest, post_id: UUID) -> dict[str, Any]:
    p = _post(request, post_id)
    p.status = PageStatus.UNPUBLISHED
    p.save(update_fields=["status", "updated_at"])
    audit(request.user, "post.unpublish", p)
    return _post_json(p, full=True)


@router.post("/home/import/wordpress")
def import_wordpress(request: HttpRequest, file: File[UploadedFile]) -> dict[str, Any]:
    """Import a WordPress export (WXR) as drafts, with redirects from the old addresses."""
    h = _home(request)
    if file.size > 30 * 1024 * 1024:
        raise HttpError(422, "That file is too big (30 MB at most).")
    try:
        result = import_wxr(h, file.read())
    except ValueError as exc:
        raise HttpError(422, str(exc)) from exc
    audit(request.user, "home.import_wordpress", h, posts=result["count"])
    return result


@router.get("/home/export", response=None)
def export(request: HttpRequest) -> HttpResponse:
    """Everything on your homepage, to take anywhere: posts as Markdown with their details,
    their pictures, redirects and the homepage itself."""
    h = _home(request)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("homepage.json", json.dumps(_home_json(h), indent=2, ensure_ascii=False))
        for p in h.posts.all():
            meta = {k: (v.isoformat() if hasattr(v, "isoformat") else v)
                    for k, v in _post_json(p, full=True).items() if k != "body"}  # fmt: skip
            z.writestr(f"posts/{p.slug}.md", p.body)
            z.writestr(f"posts/{p.slug}.json", json.dumps(meta, indent=2, ensure_ascii=False))
            for i in p.images.select_related("file"):
                name = re.sub(r"[^\w.\- ]", "_", i.file.name)
                with i.file.original.open("rb") as src:
                    z.writestr(f"images/{i.file_id}-{name}", src.read())
        rows = ["old_path,new_path"] + [
            f"{r.old_path},/h/{h.slug}/{r.post.slug}/" for r in Redirect.objects.filter(homepage=h)
        ]
        z.writestr("redirects.csv", "\n".join(rows) + "\n")
        z.writestr("README.txt", "Your ArchiveHub homepage. Posts are Markdown (posts/*.md) "
                   "with their details beside them (posts/*.json); pictures are the originals "
                   "you uploaded; redirects.csv maps old addresses to new ones.\n")  # fmt: skip
    audit(request.user, "home.export", h)
    response = HttpResponse(buf.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{h.slug}-homepage.zip"'
    return response
