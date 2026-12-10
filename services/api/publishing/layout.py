"""A homepage's design: its pages, the widgets on each and its theme.

The layout is plain JSON, kept twice on the homepage: the published one everyone sees and
a draft that the editor and chat change. Every change, from either, goes through
`apply()`, which validates it against WIDGETS, so nothing malformed or unsafe is stored.
Publishing copies the draft; each publish and each change is kept for undo.

    {"theme": {...}, "pages": [{"slug": "", "title": "Home",
        "widgets": [{"id": "w1a2b3", "type": "intro", "width": "full", "settings": {...}}]}]}
"""

from __future__ import annotations

import copy
import re
import secrets
from typing import Any

from django.utils.text import slugify

MAX_PAGES = 12
MAX_WIDGETS = 40
WIDTHS = ("full", "half", "third")
KINDS = ("note", "article", "photo", "video", "wiki")
FEED_KINDS = list(KINDS[:4])
WIKI_TOPICS = ("person", "family", "place", "period", "idea", "other")

# name: (type, default, limit). Types: str (limit = max length), text (Markdown subset),
# int (limit = (min, max)), bool, choice (limit = options), kinds (list of post kinds),
# file (an Archive file id), post (a post id), links, timeline.
F = tuple[str, Any, Any]
WIDGETS: dict[str, dict[str, Any]] = {
    "intro": {"label": "Introduction", "help": "Who you are, with a photo",
              "fields": {"heading": ("str", "", 200), "text": ("text", "", 5000),
                         "photo": ("file", "", None)}},
    "text": {"label": "Text", "help": "A heading and some words",
             "fields": {"heading": ("str", "", 200), "text": ("text", "", 20000)}},
    "feed": {"label": "Feed", "help": "Your latest posts of the kinds you choose",
             "fields": {"heading": ("str", "Latest", 200), "kinds": ("kinds", FEED_KINDS, None),
                        "limit": ("int", 10, (1, 50))}},
    "blog": {"label": "Blog", "help": "Your articles, newest first",
             "fields": {"heading": ("str", "Blog", 200), "limit": ("int", 20, (1, 100)),
                        "show_summaries": ("bool", True, None)}},
    "notes": {"label": "Short posts", "help": "Your notes, like a timeline",
              "fields": {"heading": ("str", "Notes", 200), "limit": ("int", 10, (1, 50))}},
    "gallery": {"label": "Gallery", "help": "Pictures, drawings and art from your posts",
                "fields": {"heading": ("str", "Gallery", 200), "limit": ("int", 12, (1, 60)),
                           "columns": ("int", 3, (2, 5))}},
    "videos": {"label": "Videos", "help": "Your video posts",
               "fields": {"heading": ("str", "Videos", 200), "limit": ("int", 4, (1, 20))}},
    "wiki": {"label": "Wiki index", "help": "Your wiki pages, grouped by topic",
             "fields": {"heading": ("str", "Wiki", 200),
                        "topic": ("choice", "", ("",) + WIKI_TOPICS)}},
    "featured": {"label": "Featured post", "help": "One post, shown large",
                 "fields": {"post": ("post", "", None)}},
    "links": {"label": "Links", "help": "Your other sites and accounts",
              "fields": {"heading": ("str", "Elsewhere", 200), "items": ("links", [], 30)}},
    "timeline": {"label": "Timeline", "help": "Dates and what happened",
                 "fields": {"heading": ("str", "Timeline", 200), "items": ("timeline", [], 200)}},
}  # fmt: skip

THEME = {
    "accent": ("choice", "green", ("green", "blue", "plum", "rust", "ink")),
    "font": ("choice", "serif", ("serif", "sans")),
    "header": ("choice", "simple", ("simple", "banner")),
    "banner": ("file", "", None),
}
ACCENTS = {"green": "#1f5c4d", "blue": "#24507a", "plum": "#6b3fa0", "rust": "#9a4614",
           "ink": "#14322c"}  # fmt: skip


class LayoutError(ValueError):
    pass


def _id() -> str:
    return "w" + secrets.token_hex(3)


def widget(type_: str, width: str = "full", **settings) -> dict[str, Any]:
    spec = WIDGETS[type_]
    clean = {k: copy.deepcopy(d) for k, (_, d, _) in spec["fields"].items()}
    clean.update(_settings(type_, settings))
    return {"id": _id(), "type": type_, "width": width, "settings": clean}


def default_layout(intro: str = "") -> dict[str, Any]:
    return {
        "theme": {k: d for k, (_, d, _) in THEME.items()},
        "pages": [
            {"slug": "", "title": "Home", "widgets": [
                widget("intro", heading="About", text=intro), widget("feed")]},
            {"slug": "blog", "title": "Blog", "widgets": [widget("blog")]},
            {"slug": "wiki", "title": "Wiki", "widgets": [widget("wiki")]},
            {"slug": "gallery", "title": "Gallery", "widgets": [widget("gallery")]},
        ],
    }  # fmt: skip


def _url(v: Any) -> str:
    v = str(v or "").strip()[:500]
    if v and not re.match(r"^https?://[^\s<>\"']+$", v):
        raise LayoutError("Links must start with http:// or https://")
    return v


def _field(name: str, spec: F, value: Any) -> Any:
    kind, _default, limit = spec
    if kind in ("str", "text"):
        if not isinstance(value, str):
            raise LayoutError(f"{name} should be text.")
        return value[: (limit or 20000)]
    if kind == "int":
        try:
            n = int(value)
        except (TypeError, ValueError) as exc:
            raise LayoutError(f"{name} should be a number.") from exc
        return max(limit[0], min(limit[1], n))
    if kind == "bool":
        return bool(value)
    if kind == "choice":
        if value not in limit:
            raise LayoutError(f"{name} should be one of: {', '.join(o or '(any)' for o in limit)}.")
        return value
    if kind == "kinds":
        if not isinstance(value, list) or not value or any(k not in KINDS for k in value):
            raise LayoutError(f"{name} should list some of: {', '.join(KINDS)}.")
        return list(dict.fromkeys(value))
    if kind in ("file", "post"):
        v = str(value or "")
        if v and not re.match(r"^[0-9a-f-]{36}$", v):
            raise LayoutError(f"{name} should be an id.")
        return v
    if kind == "links":
        if not isinstance(value, list):
            raise LayoutError("Links should be a list.")
        return [{"label": str(i.get("label", ""))[:100] or _url(i.get("url")),
                 "url": _url(i.get("url"))} for i in value[:limit] if i.get("url")]  # fmt: skip
    if kind == "timeline":
        if not isinstance(value, list):
            raise LayoutError("The timeline should be a list.")
        return [{"when": str(i.get("when", ""))[:40], "text": str(i.get("text", ""))[:500]}
                for i in value[:limit] if str(i.get("text", "")).strip()]  # fmt: skip
    raise LayoutError(f"Unknown field type {kind}")  # pragma: no cover


def _settings(type_: str, settings: dict[str, Any]) -> dict[str, Any]:
    fields = WIDGETS[type_]["fields"]
    unknown = set(settings) - set(fields)
    if unknown:
        raise LayoutError(f"A {type_} widget has no {', '.join(sorted(unknown))}.")
    return {k: _field(k, fields[k], v) for k, v in settings.items()}


def _page(layout: dict, slug: str) -> dict[str, Any]:
    for p in layout["pages"]:
        if p["slug"] == slug:
            return p
    raise LayoutError(f"There's no page “{slug or 'Home'}”.")


def _find(layout: dict, widget_id: str) -> tuple[dict, int]:
    for p in layout["pages"]:
        for i, w in enumerate(p["widgets"]):
            if w["id"] == widget_id:
                return p, i
    raise LayoutError(f"There's no widget {widget_id}.")


def apply(layout: dict[str, Any], op: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """One change to a copy of the layout. Returns the new layout and what changed."""
    out = copy.deepcopy(layout)
    kind = op.get("op")
    if kind == "add_widget":
        type_ = op.get("type")
        if type_ not in WIDGETS:
            raise LayoutError(f"There's no {type_} widget. Choose from: {', '.join(WIDGETS)}.")
        page = _page(out, op.get("page", ""))
        if sum(len(p["widgets"]) for p in out["pages"]) >= MAX_WIDGETS:
            raise LayoutError(f"A homepage can have up to {MAX_WIDGETS} widgets.")
        w = widget(type_, _width(op.get("width", "full")), **(op.get("settings") or {}))
        pos = op.get("position")
        page["widgets"].insert(len(page["widgets"]) if pos is None else int(pos), w)
        return out, f"Added {WIDGETS[type_]['label']} to {page['title']} ({w['id']})."
    if kind == "update_widget":
        page, i = _find(out, op.get("id", ""))
        w = page["widgets"][i]
        w["settings"].update(_settings(w["type"], op.get("settings") or {}))
        if "width" in op:
            w["width"] = _width(op["width"])
        return out, f"Changed {WIDGETS[w['type']]['label']} on {page['title']}."
    if kind == "move_widget":
        page, i = _find(out, op.get("id", ""))
        w = page["widgets"].pop(i)
        dest = _page(out, op.get("page", page["slug"]))
        pos = max(0, min(int(op.get("position", len(dest["widgets"]))), len(dest["widgets"])))
        dest["widgets"].insert(pos, w)
        return out, f"Moved {WIDGETS[w['type']]['label']} to place {pos + 1} on {dest['title']}."
    if kind == "remove_widget":
        page, i = _find(out, op.get("id", ""))
        w = page["widgets"].pop(i)
        return out, f"Removed {WIDGETS[w['type']]['label']} from {page['title']}."
    if kind == "add_page":
        title = str(op.get("title", "")).strip()[:60]
        slug = slugify(op.get("slug") or title)[:40]
        if not title or not slug or slug in RESERVED_PAGES:
            raise LayoutError("Give the page a title (and not one of: page, images, media).")
        if any(p["slug"] == slug for p in out["pages"]):
            raise LayoutError(f"There's already a page called “{slug}”.")
        if len(out["pages"]) >= MAX_PAGES:
            raise LayoutError(f"A homepage can have up to {MAX_PAGES} pages.")
        out["pages"].append({"slug": slug, "title": title, "widgets": []})
        return out, f"Added the page {title}."
    if kind == "update_page":
        page = _page(out, op.get("page", ""))
        if op.get("title"):
            page["title"] = str(op["title"]).strip()[:60]
        if "position" in op and page["slug"]:  # Home stays first
            out["pages"].remove(page)
            out["pages"].insert(max(1, min(int(op["position"]), len(out["pages"]))), page)
        return out, f"Changed the page {page['title']}."
    if kind == "remove_page":
        page = _page(out, op.get("page", ""))
        if not page["slug"]:
            raise LayoutError("The Home page can't be removed.")
        out["pages"].remove(page)
        return out, f"Removed the page {page['title']}."
    if kind == "set_theme":
        values = op.get("theme") or {}
        unknown = set(values) - set(THEME)
        if unknown:
            raise LayoutError(f"The theme has no {', '.join(sorted(unknown))}.")
        out["theme"].update({k: _field(k, THEME[k], v) for k, v in values.items()})
        return out, "Changed the look."
    raise LayoutError(
        "Unknown change. Use add_widget, update_widget, move_widget, remove_widget, "
        "add_page, update_page, remove_page or set_theme."
    )


RESERVED_PAGES = {"page", "images", "media"}


def _width(v: str) -> str:
    if v not in WIDTHS:
        raise LayoutError(f"Width should be one of: {', '.join(WIDTHS)}.")
    return v


def validate(layout: Any) -> dict[str, Any]:
    """A whole layout sent by the editor: rebuilt through the same checks."""
    if not isinstance(layout, dict) or not isinstance(layout.get("pages"), list):
        raise LayoutError("That isn't a homepage layout.")
    pages = layout["pages"]
    if not pages or pages[0].get("slug") != "":
        raise LayoutError("The first page must be Home.")
    if len(pages) > MAX_PAGES:
        raise LayoutError(f"A homepage can have up to {MAX_PAGES} pages.")
    out: dict[str, Any] = {"theme": {k: d for k, (_, d, _) in THEME.items()}, "pages": []}
    out["theme"].update({k: _field(k, THEME[k], v) for k, v in (layout.get("theme") or {}).items()
                         if k in THEME})  # fmt: skip
    seen_pages, seen_ids, total = set(), set(), 0
    for p in pages:
        slug = p.get("slug", "")
        if slug and (slugify(slug) != slug or slug in RESERVED_PAGES):
            raise LayoutError(f"“{slug}” can't be a page address.")
        if slug in seen_pages:
            raise LayoutError(f"Two pages share the address “{slug}”.")
        seen_pages.add(slug)
        title = str(p.get("title", "")).strip()[:60] or "Untitled"
        widgets = []
        for w in p.get("widgets", []):
            total += 1
            if w.get("type") not in WIDGETS:
                raise LayoutError(f"There's no {w.get('type')} widget.")
            wid = str(w.get("id", ""))
            if not re.match(r"^w[0-9a-f]{6}$", wid) or wid in seen_ids:
                wid = _id()
            seen_ids.add(wid)
            settings = {
                k: copy.deepcopy(d) for k, (_, d, _) in WIDGETS[w["type"]]["fields"].items()
            }
            settings.update(_settings(w["type"], w.get("settings") or {}))
            widgets.append({"id": wid, "type": w["type"], "width": _width(w.get("width", "full")),
                            "settings": settings})  # fmt: skip
        out["pages"].append({"slug": slug, "title": title, "widgets": widgets})
    if total > MAX_WIDGETS:
        raise LayoutError(f"A homepage can have up to {MAX_WIDGETS} widgets.")
    return out


def describe(layout: dict[str, Any]) -> list[dict[str, Any]]:
    """A compact view for chat: pages and their widgets in order."""
    return [
        {"page": p["slug"], "title": p["title"],
         "widgets": [{"id": w["id"], "type": w["type"], "width": w["width"],
                      "settings": w["settings"]} for w in p["widgets"]]}
        for p in layout["pages"]
    ]  # fmt: skip


def catalogue() -> list[dict[str, Any]]:
    return [
        {"type": t, "label": s["label"], "help": s["help"],
         "fields": {k: {"type": f[0], "default": f[1],
                        "options": list(f[2]) if f[0] == "choice" else None}
                    for k, f in s["fields"].items()}}
        for t, s in WIDGETS.items()
    ]  # fmt: skip
