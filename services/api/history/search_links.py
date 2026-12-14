"""Ready search links and the archives to try, for a person's name, years and countries.

Nothing is fetched here: a link only goes to the other site when the person opens it.
Templates come from the source directory (`Source.search_url`) and may use {given},
{surname}, {year_from}, {year_to}, {place} and {q}; an empty value drops its parameter.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote

from .countries import WORLDWIDE, countries_in, describe
from .models import Source

PLACEHOLDERS = {"given", "surname", "year_from", "year_to", "place", "q"}
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def valid_template(template: str) -> bool:
    return template.startswith("https://") and set(_PLACEHOLDER.findall(template)) <= PLACEHOLDERS


@dataclass
class Who:
    given: str = ""
    surname: str = ""
    year_from: int | None = None
    year_to: int | None = None
    place: str = ""

    @classmethod
    def from_name(cls, name: str, **kw) -> Who:
        """ "John William Smith" → given "John William", surname "Smith"."""
        words = re.sub(r"[/()]", " ", name).split()
        return cls(given=" ".join(words[:-1]), surname=words[-1] if words else "", **kw)

    @property
    def q(self) -> str:
        return " ".join(x for x in (self.given, self.surname) if x)


def fill(template: str, who: Who) -> str | None:
    if not valid_template(template):
        return None
    values = {
        "given": who.given,
        "surname": who.surname,
        "year_from": who.year_from or "",
        "year_to": who.year_to or "",
        "place": who.place,
        "q": who.q,
    }
    if "{q}" in template and not who.q:
        return None
    if "{surname}" in template and not who.surname:
        return None
    url = template
    for key, value in values.items():
        url = url.replace("{" + key + "}", quote(str(value), safe=""))
    url = re.sub(r"(?<=[?&])[\w.\[\]]+=(?=&|$)", "", url)  # drop empty parameters
    url = re.sub(r"&{2,}", "&", url).replace("?&", "?").rstrip("&?")
    return url


def _entry(s: Source, url: str | None) -> dict:
    return {
        "key": s.key,
        "name": s.name,
        "url": url or s.url,
        "searches": bool(url),
        "site": s.url,
        "what": s.description,
        "how": s.how_to_search,
        "covers": describe(s.countries) if s.countries else s.coverage_area,
        "cost": s.get_cost_display(),
        "conditions": s.conditions,
        "record_types": s.record_types,
        "period": _period(s.period_from, s.period_to),
        "checked": s.review_status != "not_checked",
    }


def _period(start: int | None, end: int | None) -> str:
    if start and end:
        return f"{start}–{end}"
    return f"from {start}" if start else f"to {end}" if end else ""


# Record types that can name a person; other sources (songs, art, maps) stay in the directory.
PEOPLE_RECORDS = {
    "births", "marriages", "deaths", "parish registers", "church registers",
    "civil registration", "census", "censuses", "military", "military records", "war dead",
    "cemeteries", "graves and memorials", "probate", "newspapers", "trade directories",
    "directories", "criminal trials", "university registers", "official notices",
    "insolvency", "life stories", "oral history", "revision lists", "confession lists",
    "migration", "family trees", "household books", "deportation records",
    "repression records", "Holocaust records", "forced labour", "displaced persons",
    "record images", "archive catalogues", "catalogue descriptions", "licensee lists",
    "clergy", "nobility",
}  # fmt: skip


# The UK's nations and the Crown dependencies keep separate records.
NATIONS = {
    "england": r"\bengland\b|\benglish\b",
    "scotland": r"scotland|scottish|\bkirk\b",
    "wales": r"\bwales\b|\bwelsh\b|cymru",
    "northern ireland": r"northern ireland|\bproni\b|\bgroni\b|\bulster\b",
    "ireland": r"\bireland\b|\birish\b",
    "channel islands": r"jersey|guernsey|priaulx|alderney|\bsark\b",
    "isle of man": r"isle of man|\bmanx\b",
}


def nations_in(text: str) -> set[str]:
    low = text.lower()
    found = {n for n, pattern in NATIONS.items() if re.search(pattern, low)}
    if "northern ireland" in found and not re.search(r"(?<!northern )ireland", low):
        found.discard("ireland")
    return found


def _about_people(s: Source) -> bool:
    return "genealogy" in (s.tags or []) or bool(PEOPLE_RECORDS & set(s.record_types or []))


def _for_everyone(s: Source) -> bool:
    """Worldwide as its main coverage ("*" first), and about people rather than research
    papers. A regional source that also lists "*" (say, for emigrants) is shown only for its
    own countries."""
    codes = s.countries or []
    return bool(codes) and codes[0] == WORLDWIDE and "research" not in (s.record_types or [])


def _fits_years(s: Source, who: Who) -> bool:
    lo, hi = who.year_from, who.year_to
    if lo is None and hi is None:
        return True
    lo, hi = lo or hi, hi or lo
    if s.period_from and hi and hi + 100 < s.period_from:
        return False  # a life can show up in records for many years after birth
    return not (s.period_to and lo and lo > s.period_to)


def for_person(who: Who, places: list[str], limit_archives: int = 40) -> dict:
    """Search links and archives for the countries a person's places name.

    Returns {"countries": [...], "links": [...], "archives": [...], "note": ...}. Links are
    sites that take a search in their address (filled in); archives are the other sources
    for those countries, with advice on how to search them.
    """
    countries: list[str] = []
    for place in places:
        for c in countries_in(place):
            if c not in countries:
                countries.append(c)
    wanted = set(countries)
    links, archives = [], []
    sources = Source.objects.exclude(url="").order_by("name")
    local, world = [], []
    for s in sources:
        codes = set(s.countries or [])
        if wanted & codes:
            local.append(s)
        elif _for_everyone(s):
            world.append(s)
    # The person's own nation first (England, not Scotland or Jersey), then genealogy
    # catalogue entries, which say how to search.
    theirs = set().union(*(nations_in(p) for p in places)) if places else set()

    def elsewhere(s: Source) -> bool:
        named = nations_in(s.name) or nations_in(s.description)
        return bool(theirs and named and not named & theirs)

    local.sort(key=lambda s: (elsewhere(s), not s.how_to_search, s.name.lower()))
    for s in local + world:
        if not _fits_years(s, who) or not _about_people(s):
            continue
        url = fill(s.search_url, who) if s.search_url else None
        if url:
            links.append(_entry(s, url))
        elif s in local and len(archives) < limit_archives:
            archives.append(_entry(s, None))
    if countries:
        note = (
            f"Sites for {describe(countries)} and worldwide, from the places in this tree. A "
            "search link only opens the other site's own search; nothing is sent until you open it."
        )
    else:
        note = (
            "None of this person's places names a country, county or region, so only "
            "worldwide sites are shown. Add one (for example “Newbury, Berkshire, England”) to "
            "see local archives."
        )
    return {
        "countries": [{"code": c, "name": describe([c])} for c in countries],
        "links": links,
        "archives": archives,
        "note": note,
    }
