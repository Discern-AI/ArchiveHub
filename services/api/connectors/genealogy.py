"""Free genealogy sources searched live, with no key (WP16, ADR-057).

- Open Archives (openarchieven.nl): civil and church records from Dutch and Belgian archives
  and some others. Free API, 4 requests a second per address, descriptive User-Agent asked.
- WikiTree: one shared family tree; public profiles only. A lead, never proof.
- Internet Archive: digitised books, directories and histories (catalogue details only).

Living people stay out (ADR-015): Open Archives is asked only for records at least 100 years
old, and WikiTree profiles with no death date are dropped unless the person was born more
than 110 years ago.
"""

from __future__ import annotations

import re
import time
from typing import Any

from .base import BadQuery, ConnectorRecord, NotFound, Page, encode_cursor
from .live import OpenConnector, _clip, _first, _page_number, _require_query, _size

RECORD_AGE = 100  # years before a record is old enough to show
PROFILE_AGE = 110  # a profile without a death date counts as possibly living until then


def _this_year() -> int:
    return time.gmtime().tm_year


def _year(text: Any) -> int | None:
    m = re.search(r"\b(\d{4})\b", str(text or ""))
    return int(m.group(1)) if m else None


# --- Open Archives -----------------------------------------------------------------------


class OpenArchivesConnector(OpenConnector):
    key = "open-archives"
    name = "Open Archives (Netherlands, Belgium and more)"
    source_key = "openarchieven"
    storage = "reference_only"
    licence = "Per archive: mostly CC0 1.0, some CC BY-SA 4.0"
    attribution = "Open Archives (openarchieven.nl) and the archive holding each record"
    description = (
        "Births, marriages, deaths, baptisms, burials, population registers and more from over "
        "200 archives, mostly in the Netherlands and Belgium. Records at least 100 years old."
    )
    api = "https://api.openarch.nl/1.1/records"
    min_interval = 0.3  # their limit is 4 requests a second per address
    max_page_size = 100
    ID = re.compile(r"[a-z0-9_-]{2,20}:[0-9A-Fa-f-]{36}")

    def _until(self) -> int:
        return _this_year() - RECORD_AGE

    def search(self, query: str, cursor: str | None = None, page_size: int = 25) -> Page:
        q = _require_query(query, self.name)
        size = _size(page_size, self.max_page_size)
        page = _page_number(cursor)
        until = self._until()
        # Their search reads a period at the end of the name ("Jan Jansen 1850-1860").
        m = re.search(r"\s(\d{4})(?:\s*-\s*(\d{4}))?\s*$", q)
        if m:
            start, end = int(m.group(1)), int(m.group(2) or m.group(1))
            if start > until:
                return Page(records=[], searched=self._searched(q))
            name = f"{q[: m.start()].strip()} {start}-{min(end, until)}"
        else:
            name = f"{q} 1000-{until}"
        data = self.get(
            f"{self.api}/search.json",
            {"name": name, "lang": "en", "number_show": size, "start": (page - 1) * size},
        )
        response = data.get("response") or {}
        docs = [d for d in response.get("docs") or [] if self._old_enough(d)]
        total = int(response.get("number_found") or 0)
        return Page(
            records=[self._record(d) for d in docs],
            next_cursor=encode_cursor({"page": page + 1}) if page * size < total else None,
            searched=self._searched(q),
        )

    def _searched(self, q: str) -> str:
        return f"Open Archives (live) for “{q}”, records up to {self._until()}"

    def _old_enough(self, d: dict[str, Any]) -> bool:
        year = (d.get("eventdate") or {}).get("year")
        return isinstance(year, int) and year <= self._until()

    def get_record(self, record_id: str) -> ConnectorRecord:
        # Built from the ID: the record page itself is on Open Archives.
        if not self.ID.fullmatch(record_id):
            raise NotFound(record_id)
        return ConnectorRecord(
            connector=self.key,
            id=record_id,
            title=f"Open Archives record {record_id}",
            description="Open it on Open Archives to read the record and see the scan.",
            record_type="archive record",
            url=f"https://www.openarchieven.nl/{record_id}/en",
            rights=self.licence,
            attribution=self.attribution,
        )

    def _record(self, d: dict[str, Any]) -> ConnectorRecord:
        archive, identifier = str(d.get("archive_code", "")), str(d.get("identifier", ""))
        ed = d.get("eventdate") or {}
        parts = [ed.get(k) for k in ("year", "month", "day")]
        date = "-".join(f"{v:02d}" for v in parts if isinstance(v, int))
        place = d.get("eventplace")
        place = ", ".join(place) if isinstance(place, list) else str(place or "")
        person = str(d.get("personname", "")).lstrip("# ").strip()
        role, event = d.get("relationtype", ""), d.get("eventtype", "")
        return ConnectorRecord(
            connector=self.key,
            id=f"{archive}:{identifier}",
            title=f"{person}: {role.lower()} in a {event.lower()} record".strip(": "),
            description=_clip(
                " · ".join(x for x in (d.get("sourcetype", ""), place, d.get("archive", "")) if x)
            ),
            record_type=str(d.get("sourcetype", "") or event).lower(),
            url=str(d.get("url") or f"https://www.openarchieven.nl/{archive}:{identifier}/en"),
            date_text=date,
            fields={"role": role, "event": event, "place": place, "archive": d.get("archive", "")},
            rights=self.licence,
            attribution=self.attribution,
        )


# --- WikiTree ------------------------------------------------------------------------------


class WikiTreeConnector(OpenConnector):
    key = "wikitree"
    name = "WikiTree"
    source_key = "wikitree"
    storage = "reference_only"
    licence = "Profiles are written by WikiTree members; reuse follows WikiTree's terms"
    attribution = "WikiTree, the free family tree"
    description = (
        "One shared family tree written by volunteers, with sources on many profiles. Public "
        "profiles of people who have died only. A lead to the records, not proof."
    )
    api = "https://api.wikitree.com/api.php"
    app_id = "ArchiveHub"  # WikiTree asks every application to name itself
    min_interval = 1.0
    max_page_size = 50
    FIELDS = (
        "Id,Name,FirstName,LastNameAtBirth,LastNameCurrent,BirthDate,DeathDate,"
        "BirthLocation,DeathLocation"
    )
    KEY = re.compile(r"[^\W\d_][\w' .-]*-\d+", re.UNICODE)

    def search(self, query: str, cursor: str | None = None, page_size: int = 25) -> Page:
        q = _require_query(query, self.name)
        words = q.split()
        size = _size(page_size, self.max_page_size)
        page = _page_number(cursor)
        params = {
            "action": "searchPerson",
            "LastName": words[-1],
            "FirstName": " ".join(words[:-1]),
            "limit": size,
            "start": (page - 1) * size,
            "fields": self.FIELDS,
            "appId": self.app_id,
        }
        data = self.get(self.api, params)
        block = data[0] if isinstance(data, list) and data else data
        if not isinstance(block, dict):
            raise BadQuery("Unexpected answer from WikiTree")
        matches = block.get("matches") or []
        shown = [m for m in matches if self._shown(m)]
        total = int(block.get("total") or 0)
        return Page(
            records=[self._record(m) for m in shown],
            next_cursor=encode_cursor({"page": page + 1}) if page * size < total else None,
            searched=f"WikiTree (live) for “{q}”, people who have died",
        )

    @staticmethod
    def _shown(m: dict[str, Any]) -> bool:
        """Only people known to have died, or born too long ago to be living."""
        died = _year(m.get("DeathDate"))
        born = _year(m.get("BirthDate"))
        if died:
            return True
        return born is not None and born <= _this_year() - PROFILE_AGE

    def get_record(self, record_id: str) -> ConnectorRecord:
        if not self.KEY.fullmatch(record_id):
            raise NotFound(record_id)
        data = self.get(
            self.api,
            {"action": "getProfile", "key": record_id, "fields": self.FIELDS, "appId": self.app_id},
        )
        block = data[0] if isinstance(data, list) and data else {}
        profile = (block or {}).get("profile") or {}
        if not profile.get("Name") or not self._shown(profile):
            raise NotFound(record_id)
        return self._record(profile)

    def _record(self, m: dict[str, Any]) -> ConnectorRecord:
        def date(value: Any) -> str:
            text = str(value or "")
            return "?" if not text or text.startswith("0000") else text.replace("-00", "")

        first, birth_name = _first(m.get("FirstName")), _first(m.get("LastNameAtBirth"))
        current = _first(m.get("LastNameCurrent"))
        name = " ".join(x for x in (first, birth_name) if x) or str(m.get("Name"))
        if current and current != birth_name:
            name += f" (later {current})"
        places = [p for p in (m.get("BirthLocation"), m.get("DeathLocation")) if p]
        return ConnectorRecord(
            connector=self.key,
            id=str(m.get("Name")),
            title=name,
            description=_clip(
                f"{date(m.get('BirthDate'))} – {date(m.get('DeathDate'))}"
                + (f" · {' / '.join(places)}" if places else "")
            ),
            record_type="family tree profile",
            url=f"https://www.wikitree.com/wiki/{m.get('Name')}",
            date_text=f"{date(m.get('BirthDate'))} – {date(m.get('DeathDate'))}",
            fields={
                "born": m.get("BirthLocation") or "",
                "died": m.get("DeathLocation") or "",
                "note": "A shared tree written by volunteers: follow its sources.",
            },  # fmt: skip
            rights=self.licence,
            attribution=self.attribution,
        )


# --- Internet Archive (texts) ------------------------------------------------------------


class InternetArchiveTextsConnector(OpenConnector):
    key = "internet-archive"
    name = "Internet Archive books and texts"
    source_key = "internet-archive"
    storage = "metadata_only"
    licence = "Catalogue details; each item has its own rights"
    attribution = "Internet Archive"
    description = (
        "Digitised books, trade directories, parish and regimental histories and journals. "
        "Searches titles, authors and descriptions; open an item to search inside it."
    )
    api = "https://archive.org/advancedsearch.php"
    min_interval = 1.0
    max_page_size = 50
    ID = re.compile(r"[A-Za-z0-9._-]{1,100}")

    def search(self, query: str, cursor: str | None = None, page_size: int = 25) -> Page:
        q = _require_query(query, self.name)
        size = _size(page_size, self.max_page_size)
        page = _page_number(cursor)
        # Their query language: strip its operators so a name is searched as words.
        words = re.sub(r"[():\[\]{}^~*?\\\"]", " ", q)
        data = self.get(
            self.api,
            {
                "q": f"({words}) AND mediatype:texts",
                "fl[]": ["identifier", "title", "date", "creator", "description", "publisher"],
                "rows": size,
                "page": page,
                "output": "json",
            },
        )
        response = data.get("response") or {}
        docs = response.get("docs") or []
        total = int(response.get("numFound") or 0)
        return Page(
            records=[self._record(d) for d in docs if d.get("identifier")],
            next_cursor=encode_cursor({"page": page + 1}) if page * size < total else None,
            searched=f"Internet Archive books and texts (live) for “{q}”",
        )

    def get_record(self, record_id: str) -> ConnectorRecord:
        if not self.ID.fullmatch(record_id):
            raise NotFound(record_id)
        data = self.get(f"https://archive.org/metadata/{record_id}", {})
        meta = data.get("metadata") if isinstance(data, dict) else None
        if not meta or meta.get("mediatype") != "texts":
            raise NotFound(record_id)
        return self._record(meta)

    def _record(self, d: dict[str, Any]) -> ConnectorRecord:
        identifier = str(_first(d.get("identifier")))
        creator = _first(d.get("creator"))
        date = _first(d.get("date"))[:10]
        description = re.sub(r"<[^>]+>", " ", _first(d.get("description")))
        return ConnectorRecord(
            connector=self.key,
            id=identifier,
            title=_first(d.get("title")) or identifier,
            description=_clip(
                " · ".join(x for x in (creator, _first(d.get("publisher")), description) if x), 400
            ),  # fmt: skip
            record_type="book or text",
            url=f"https://archive.org/details/{identifier}",
            date_text=date,
            fields={
                "creator": creator,
                "search_inside": f"https://archive.org/details/{identifier}?q=",
            },
            rights=self.licence,
            attribution=self.attribution,
        )


GENEALOGY_CONNECTORS = (
    OpenArchivesConnector(),
    WikiTreeConnector(),
    InternetArchiveTextsConnector(),
)
