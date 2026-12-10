"""Public homepages and posts, rendered on the server for search engines and speed.

Only what's published on a homepage that's switched on is shown. The owner can see their
draft design (and a homepage that's switched off) with ?preview=draft. Pictures are
served only when attached to a published post (or used in the design), and from the
preview copy, which has had its camera data (including any GPS location) removed.
"""

from __future__ import annotations

import re
from typing import Any

from django.http import FileResponse, Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from archive.models import Derivative, FileAsset

from . import layout as design
from .models import Homepage, PageStatus, Post, PostImage, PostKind, Redirect
from .render import plain_text
from .render import render as render_body

IMAGE_ID = re.compile(r"\(image:([0-9a-f-]{36})\)")


def _homepage(request: HttpRequest, slug: str) -> tuple[Homepage, bool]:
    """The homepage, and whether the owner is previewing their draft."""
    h = get_object_or_404(Homepage, slug=slug)
    owner = request.user.is_authenticated and request.user.pk == h.owner_id
    preview = owner and request.GET.get("preview") == "draft"
    if not h.live and not preview:
        raise Http404
    return h, preview


def _published(h: Homepage):
    return h.posts.filter(status=PageStatus.PUBLISHED)


def _wiki_url(h: Homepage):
    pages = {p.title.lower(): p.slug for p in _published(h).filter(kind=PostKind.WIKI)}

    def url(title: str) -> str | None:
        slug = pages.get(title.lower())
        return f"/h/{h.slug}/{slug}/" if slug else None

    return url


def _media_url(h: Homepage, f: FileAsset | Any) -> str:
    kind = f.kind if hasattr(f, "kind") else f["kind"]
    fid = f.id if hasattr(f, "id") else f["id"]
    return f"/h/{h.slug}/{'media' if kind == 'video' else 'images'}/{fid}"


def _body(h: Homepage, p: Post, wiki_url=None) -> str:
    media = {str(i.file_id): {"caption": i.caption, "credit": i.credit,
                              "video": i.file.kind == "video", "kind": i.file.kind}
             for i in p.images.select_related("file")}  # fmt: skip
    body = p.body
    if p.kind in (PostKind.PHOTO, PostKind.VIDEO):
        # Pictures and videos added but not placed in the words go after them.
        placed = set(IMAGE_ID.findall(body))
        extra = [f"![{m['caption'] or p.title}](image:{fid})" for fid, m in media.items()
                 if fid not in placed]  # fmt: skip
        body = (
            "\n\n".join([*extra, body]) if p.kind == PostKind.VIDEO else "\n\n".join([body, *extra])
        )
    return render_body(
        body,
        lambda fid: (
            _media_url(h, {"id": fid, "kind": media[fid]["kind"]}) if fid in media else None
        ),
        media,
        wiki_url or _wiki_url(h),
    )


def _card(h: Homepage, p: Post) -> dict[str, Any]:
    images = [i for i in p.images.all() if i.file.kind == "image"]
    videos = [i for i in p.images.all() if i.file.kind == "video"]
    return {
        "p": p,
        "url": f"/h/{h.slug}/{p.slug}/",
        "words": plain_text(p.body),
        "summary": p.summary or plain_text(p.body)[:240],
        "image": _media_url(h, images[0].file) if images else "",
        "image_alt": (images[0].caption or p.title) if images else "",
        "images": [{"url": _media_url(h, i.file), "alt": i.caption or p.title} for i in images],
        "video": _media_url(h, videos[0].file) if videos else "",
    }


def _widget(h: Homepage, w: dict[str, Any], wiki_url) -> dict[str, Any]:
    s, t = w["settings"], w["type"]
    posts = _published(h).prefetch_related("images__file")
    out: dict[str, Any] = {"id": w["id"], "type": t, "width": w["width"], "s": s}
    if t in ("intro", "text"):
        out["html"] = render_body(s.get("text", ""), lambda _id: None, None, wiki_url)
        if t == "intro" and s.get("photo"):
            used = Derivative.objects.filter(file_id=s["photo"], kind="thumbnail",
                                             file__project__owner=h.owner).exists()  # fmt: skip
            out["photo"] = f"/h/{h.slug}/images/{s['photo']}" if used else ""
    elif t == "feed":
        out["cards"] = [_card(h, p) for p in posts.filter(kind__in=s["kinds"], in_feed=True)
                        [: s["limit"]]]  # fmt: skip
    elif t == "blog":
        out["cards"] = [_card(h, p) for p in posts.filter(kind=PostKind.ARTICLE)[: s["limit"]]]
    elif t == "notes":
        out["cards"] = [_card(h, p) for p in posts.filter(kind=PostKind.NOTE)[: s["limit"]]]
    elif t == "videos":
        out["cards"] = [_card(h, p) for p in posts.filter(kind=PostKind.VIDEO)[: s["limit"]]]
    elif t == "gallery":
        pics = []
        for p in posts.filter(kind__in=[PostKind.PHOTO, PostKind.ARTICLE, PostKind.NOTE]):
            for i in p.images.all():
                if i.file.kind == "image":
                    pics.append({"url": _media_url(h, i.file), "alt": i.caption or p.title,
                                 "post": f"/h/{h.slug}/{p.slug}/", "credit": i.credit})  # fmt: skip
            if len(pics) >= s["limit"]:
                break
        out["pictures"] = pics[: s["limit"]]
    elif t == "wiki":
        pages = posts.filter(kind=PostKind.WIKI).order_by("title")
        if s.get("topic"):
            pages = pages.filter(topic=s["topic"])
        groups: dict[str, list] = {}
        for p in pages:
            groups.setdefault(p.get_topic_display() or "Other", []).append(_card(h, p))
        out["groups"] = sorted(groups.items())
    elif t == "featured":
        p = posts.filter(pk=s["post"]).first() if s.get("post") else None
        out["card"] = _card(h, p) if p else None
        if p:
            out["html"] = _body(h, p, wiki_url) if p.kind == PostKind.NOTE else ""
    elif t in ("links", "timeline"):
        out["items"] = s.get("items", [])
    return out


def _page_context(h: Homepage, preview: bool, slug: str) -> dict[str, Any]:
    layout = (h.draft_layout if preview else h.layout) or design.default_layout(h.about)
    page = next((p for p in layout["pages"] if p["slug"] == slug), None)
    if page is None:
        raise Http404
    wiki_url = _wiki_url(h)
    theme = layout.get("theme", {})
    banner = ""
    if theme.get("header") == "banner" and theme.get("banner"):
        banner = f"/h/{h.slug}/images/{theme['banner']}"
    return {
        "h": h, "page": page, "pages": layout["pages"], "preview": preview,
        "accent": design.ACCENTS.get(theme.get("accent"), design.ACCENTS["green"]),
        "sans": theme.get("font") == "sans", "banner": banner,
        "widgets": [_widget(h, w, wiki_url) for w in page["widgets"]],
    }  # fmt: skip


def homepage(request: HttpRequest, slug: str) -> HttpResponse:
    h, preview = _homepage(request, slug)
    return render(request, "publishing/page.html", _page_context(h, preview, ""))


def page(request: HttpRequest, slug: str, page_slug: str) -> HttpResponse:
    h, preview = _homepage(request, slug)
    return render(request, "publishing/page.html", _page_context(h, preview, page_slug))


def post(request: HttpRequest, slug: str, post_slug: str) -> HttpResponse:
    h, preview = _homepage(request, slug)
    p = _published(h).filter(slug=post_slug).first()
    if p is None:
        r = Redirect.objects.filter(homepage=h, old_path__in=[f"/{post_slug}/", f"/{post_slug}"])
        if r.exists() and r.first().post.status == PageStatus.PUBLISHED:
            return redirect(f"/h/{h.slug}/{r.first().post.slug}/", permanent=True)
        raise Http404
    ctx = _page_context(h, preview, "")
    wiki_url = _wiki_url(h)
    ctx.update({"p": p, "body": _body(h, p, wiki_url), "card": _card(h, p)})
    if p.kind == PostKind.WIKI:
        # Other wiki pages that link here.
        needle = f"[[{p.title.lower()}"
        ctx["linked_from"] = [
            {"title": o.title, "url": f"/h/{h.slug}/{o.slug}/"}
            for o in _published(h).filter(kind=PostKind.WIKI).exclude(pk=p.pk)
            if needle in o.body.lower()
        ]
    return render(request, "publishing/post.html", ctx)


def _used_publicly(h: Homepage, file_id: str) -> bool:
    if PostImage.objects.filter(
        file_id=file_id, post__homepage=h, post__status=PageStatus.PUBLISHED
    ).exists():
        return True
    # Pictures chosen for the design itself (an intro photo, a banner).
    layout = h.layout or {}
    used = {layout.get("theme", {}).get("banner")}
    for p in layout.get("pages", []):
        used |= {w["settings"].get("photo") for w in p["widgets"] if w["type"] == "intro"}
    return file_id in used and FileAsset.objects.filter(pk=file_id, project__owner=h.owner).exists()


def image(request: HttpRequest, slug: str, file_id: str) -> HttpResponse:
    h, preview = _homepage(request, slug)
    file_id = str(file_id)
    owner_draft = preview or (request.user.is_authenticated and request.user.pk == h.owner_id)
    allowed = _used_publicly(h, file_id) or (
        owner_draft and FileAsset.objects.filter(pk=file_id, project__owner=h.owner).exists()
    )
    thumb = (
        Derivative.objects.filter(file_id=file_id, kind="thumbnail").first() if allowed else None
    )
    if thumb is None or not thumb.file_data:
        raise Http404
    response = HttpResponse(bytes(thumb.file_data), content_type="image/jpeg")
    response["Cache-Control"] = "public, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response


VIDEO_TYPES = {".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
               ".m4v": "video/mp4", ".ogv": "video/ogg"}  # fmt: skip


def media(request: HttpRequest, slug: str, file_id: str) -> HttpResponse:
    """A video in a published post. Served as uploaded (see the check's warning)."""
    h, _ = _homepage(request, slug)
    if not PostImage.objects.filter(
        file_id=file_id, post__homepage=h, post__status=PageStatus.PUBLISHED, file__kind="video"
    ).exists():
        raise Http404
    f = get_object_or_404(FileAsset, pk=file_id)
    ext = "." + f.name.rsplit(".", 1)[-1].lower() if "." in f.name else ""
    kind = VIDEO_TYPES.get(ext, "application/octet-stream")
    response = FileResponse(f.original.open("rb"), content_type=kind)
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Disposition"] = "inline"
    return response


def old_address(request: HttpRequest, slug: str, path: str) -> HttpResponse:
    """A link from the old blog, e.g. /h/jane/2019/05/my-post/: send it to the new post."""
    h, _ = _homepage(request, slug)
    for candidate in (f"/{path}", f"/{path}/", f"/{path.rstrip('/')}"):
        r = Redirect.objects.filter(homepage=h, old_path=candidate).select_related("post").first()
        if r and r.post.status == PageStatus.PUBLISHED:
            return redirect(f"/h/{h.slug}/{r.post.slug}/", permanent=True)
    raise Http404
