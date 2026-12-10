"""One post, written for each place it can go (WP15 stage 4, ADR-056).

Each platform gets words that fit its limit, counted the way it counts them, a link back to
the homepage post when there is one, and the way to get it there: posted directly (Bluesky
and Mastodon, once connected), a share page the person finishes on the site itself, or
words to copy for apps with no way in from outside.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

URL = re.compile(r"https?://[^\s<>\"']+")


@dataclass
class Source:
    kind: str  # note | article | photo | video | wiki
    title: str
    summary: str
    body: str  # plain text, line breaks kept
    link: str  # "" when the homepage post can't be seen yet
    pictures: int = 0
    html: str = ""  # the article as HTML, for pasting into Substack


# --- Counting the way each site counts --------------------------------------------------


def graphemes(text: str) -> int:
    """Roughly what people see as characters. Joined emoji count as several, which errs on
    the safe side of a limit."""
    skip = {"‍", "︎", "️"}
    return sum(1 for c in text if c not in skip and unicodedata.category(c)[0] != "M")


def _with_short_links(text: str, url_chars: int, count: Callable[[str], int]) -> int:
    links = URL.findall(text)
    return count(URL.sub("", text)) + url_chars * len(links)


def _x_weight(text: str) -> int:
    def w(c: str) -> int:
        o = ord(c)
        light = o <= 4351 or 8192 <= o <= 8205 or 8208 <= o <= 8223 or 8242 <= o <= 8247
        return 1 if light else 2

    return sum(w(c) for c in text)


def measure_for(platform: str, limits: dict | None = None) -> Callable[[str], int]:
    if platform == "bluesky":
        return graphemes
    if platform == "mastodon":
        n = int((limits or {}).get("url_chars", 23))
        return lambda t: _with_short_links(t, n, len)
    if platform == "x":
        return lambda t: _with_short_links(t, 23, _x_weight)
    return len


# --- Fitting the words ------------------------------------------------------------------


def _cut(words: str, room: int, count: Callable[[str], int]) -> str:
    """As many whole words as fit in `room`, with … when something was left out."""
    if count(words) <= room:
        return words
    parts = words.split(" ")
    lo, hi = 0, len(parts)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if count(" ".join(parts[:mid]).rstrip(" ,;:.-–") + "…") <= room:
            lo = mid
        else:
            hi = mid - 1
    if lo == 0:  # one very long word
        out = ""
        for c in words:
            if count(out + c + "…") > room:
                break
            out += c
        return out + "…" if out else ""
    return " ".join(parts[:lo]).rstrip(" ,;:.-–") + "…"


def fit(core: str, tail: str, limit: int | None, count: Callable[[str], int]) -> str:
    """`core`, shortened if needed, then `tail` (usually the link) on its own line."""
    core = core.strip()
    sep = "\n\n" if core and tail else ""
    if limit is None or count(core + sep + tail) <= limit:
        return core + sep + tail
    room = limit - count(sep + tail)
    if room <= 1:
        return tail[:limit]
    lines = core.split("\n")
    kept: list[str] = []
    for line in lines:  # keep whole lines while they fit, then cut the next one
        trial = "\n".join([*kept, line])
        if count(trial) <= room:
            kept.append(line)
            continue
        rest = room - count("\n".join(kept) + ("\n" if kept else ""))
        cut = _cut(line, rest, count) if rest > 1 else ""
        if cut:
            kept.append(cut)
        elif kept:
            kept[-1] = kept[-1].rstrip(" ,;:.-–") + "…"
        break
    return "\n".join(kept).strip() + sep + tail


# --- What each platform gets -----------------------------------------------------------


def _teaser(s: Source, size: int) -> str:
    words = s.summary or s.body.replace("\n", " ")
    return _cut(" ".join(words.split()), size, len) if words else ""


def _core(s: Source, size: int) -> str:
    """The title and a teaser of about `size` characters (fit() trims to the real limit)."""
    if s.kind == "note":
        return s.body
    teaser = _teaser(s, size)
    return f"{s.title}\n\n{teaser}".strip() if teaser else s.title


PLATFORMS: dict[str, dict[str, Any]] = {
    "bluesky": {"name": "Bluesky", "limit": 300, "direct": True,
                "share": "https://bsky.app/intent/compose?text={text}"},
    "mastodon": {"name": "Mastodon", "limit": 500, "direct": True},
    "x": {"name": "X", "limit": 280, "share": "https://x.com/intent/post?text={text}"},
    "threads": {"name": "Threads", "limit": 500,
                "share": "https://www.threads.net/intent/post?text={text}"},
    "facebook": {"name": "Facebook", "limit": None, "link_only": True,
                 "share": "https://www.facebook.com/sharer/sharer.php?u={link}"},
    "linkedin": {"name": "LinkedIn", "limit": 3000, "link_only": True,
                 "share": "https://www.linkedin.com/sharing/share-offsite/?url={link}"},
    "instagram": {"name": "Instagram", "limit": 2200, "needs": "pictures"},
    "youtube": {"name": "YouTube", "limit": 5000, "needs": "video"},
    "tiktok": {"name": "TikTok", "limit": 2200, "needs": "video"},
    "substack": {"name": "Substack", "limit": None, "needs": "article"},
}  # fmt: skip

NOTES = {
    "bluesky": "Connect your Bluesky account to post it from here, or open Bluesky with the "
    "words filled in.",
    "mastodon": "Connect your Mastodon account to post it from here.",
    "x": "Opens X with the words filled in; you press Post there. Add pictures there yourself.",
    "threads": "Opens Threads with the words filled in; you press Post there.",
    "facebook": "Facebook only takes the link. Copy the words first, then paste them in.",
    "linkedin": "LinkedIn only takes the link. Copy the words first, then paste them in.",
    "instagram": "Post from the Instagram app: save your pictures, then paste this caption. "
    "Links in captions don't work there, so give the address in your profile.",
    "youtube": "Upload the video on YouTube, then paste the title and description.",
    "tiktok": "Upload the video in the TikTok app, then paste this caption.",
    "substack": "Start a new post on Substack and paste. Copying as formatted text keeps "
    "headings, bold and links.",
}


def applies(platform: str, s: Source) -> bool:
    needs = PLATFORMS[platform].get("needs")
    if needs == "pictures":
        return s.pictures > 0
    if needs == "video":
        return s.kind == "video"
    if needs == "article":
        return s.kind in ("article", "wiki")
    return True


def compose(platform: str, s: Source, limits: dict | None = None) -> dict[str, Any]:
    spec = PLATFORMS[platform]
    limit = spec["limit"]
    if platform == "mastodon":
        limit = int((limits or {}).get("max_characters", 500))
    count = measure_for(platform, limits)
    out: dict[str, Any] = {"platform": platform, "name": spec["name"], "note": NOTES[platform],
                           "direct": bool(spec.get("direct")), "share_url": ""}  # fmt: skip
    size = min(limit or 1200, 1200)
    if platform in ("instagram", "tiktok"):
        tail = f"More: {re.sub(r'^https?://', '', s.link)}" if s.link else ""
        text = fit(_core(s, 1200), tail, limit, count)
    elif platform == "youtube":
        out["title"] = _cut(s.title, 100, len)
        text = fit(_teaser(s, 4000), s.link, limit, count)
    elif platform == "substack":
        out["title"] = s.title
        out["subtitle"] = s.summary
        tail = f"First published on my homepage: {s.link}" if s.link else ""
        text = fit(s.body, tail, None, count)
        footer = (f'<p><em>First published on <a href="{s.link}">my homepage</a>.</em></p>'
                  if s.link else "")  # fmt: skip
        out["html"] = s.html + footer
    else:
        text = fit(_core(s, size), s.link, limit, count)
    out["text"] = text
    out["count"] = count(text)
    out["limit"] = limit
    out["fits"] = limit is None or out["count"] <= limit
    share = spec.get("share")
    if share and not (spec.get("link_only") and not s.link):
        out["share_url"] = share.format(text=quote(text, safe=""), link=quote(s.link, safe=""))
    if platform in ("facebook", "linkedin") and not s.link:
        out["note"] = (f"{spec['name']} can only share a link, and this post has none yet. "
                       "Copy the words and paste them there.")  # fmt: skip
    return out


def compose_all(s: Source, limits: dict[str, dict] | None = None) -> list[dict[str, Any]]:
    return [compose(p, s, (limits or {}).get(p)) for p in PLATFORMS if applies(p, s)]


def link_facets(text: str) -> list[dict[str, Any]]:
    """Bluesky marks links by their UTF-8 byte positions."""
    out = []
    for m in URL.finditer(text):
        url = m.group(0).rstrip(".,;:!?)")
        start = len(text[: m.start()].encode())
        out.append({
            "index": {"byteStart": start, "byteEnd": start + len(url.encode())},
            "features": [{"$type": "app.bsky.richtext.facet#link", "uri": url}],
        })  # fmt: skip
    return out
