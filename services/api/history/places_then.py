"""Places as they were named and governed in a given year (WP16 stage 6, ADR-062).

Genealogists record a place as it was at the time ("Lemberg, Galicia, Austria" for 1890),
with today's name beside it, because that is how the records of the day file it. This reads
a place and a year against our own table of changes of country and county, each with its
legal basis. A place we have nothing for gets an honest "no change recorded here".
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path
from typing import Any

from .countries import _UK_COUNTIES, countries_in, describe

DATA = Path(__file__).parent / "data" / "places_then.json"
OPEN_END = 2100
UK_COUNTIES = set(_UK_COUNTIES.split())


@cache
def _places() -> list[dict[str, Any]]:
    return json.loads(DATA.read_text("utf-8"))["places"]


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower().replace("’", "'")).strip()


def _hit(text: str, term: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(term)}(?![\w-])", text) is not None


def _match(place: str) -> tuple[dict[str, Any] | None, str]:
    """The table entry for a place, or None. A place that names another country or another
    UK county than the entry allows is not matched ("Clare, Suffolk" isn't County Clare)."""
    text = _plain(place)
    if not text:
        return None, ""
    named = set(countries_in(place))
    counties = {c for c in UK_COUNTIES if _hit(text, c)}
    best, best_term, best_rank = None, "", (False, 0)
    for entry in _places():
        if named and not named & set(entry["countries"]):
            continue
        if counties - set(entry["counties"]) and "GB" in entry["countries"]:
            continue
        regions = _region_words(entry)
        for term in entry["match"]:
            # A town is more telling than its region: "Lemberg, Galicia" is Lemberg.
            rank = (term not in regions, len(term))
            if _hit(text, term) and (best is None or rank > best_rank):
                best, best_term, best_rank = entry, term, rank
    return best, best_term


def find(place: str) -> dict[str, Any] | None:
    return _match(place)[0]


def _region_words(entry: dict[str, Any]) -> set[str]:
    words = _plain(" ".join(p["called"].replace("{place}", "") for p in entry["periods"]))
    return {t for t in entry["match"] if _hit(words, t)}


def _called(template: str, town: str, entry: dict[str, Any]) -> str:
    if _plain(town) in _region_words(entry):
        template = template.replace("{place}, ", "").replace("{place}", entry["region"])
    return template.replace("{place}", town)


def _period(p: dict[str, Any], town: str, entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "from": p["from"],
        "to": None if p["to"] >= OPEN_END else p["to"],
        "state": p["state"],
        "unit": p["unit"],
        "called": _called(p["called"], town, entry),
        "languages": p["languages"],
    }


def place_then(place: str, year: int) -> dict[str, Any]:
    place = (place or "").strip()
    entry, term = _match(place)
    if entry is None:
        codes = countries_in(place)
        where = f" It reads as {describe(codes)}." if codes else ""
        return {
            "place": place,
            "year": year,
            "found": False,
            "summary": "We have no change of country or county recorded for this place, so its "
            f"name today may be how records of {year} name it too.{where} Parish and district "
            "boundaries change more often than this: check a map of the time.",
        }
    town = re.split(r"[,;]", place)[0].strip() or entry["region"]
    today = entry.get("today_by_town", {}).get(term, entry["today"])
    then = [p for p in entry["periods"] if p["from"] <= year <= p["to"]]
    timeline = [_period(p, town, entry) for p in entry["periods"]]
    out: dict[str, Any] = {
        "place": place,
        "year": year,
        "found": True,
        "region": entry["region"],
        "today": today,
        "basis": entry["basis"],
        "then": [_period(p, town, entry) for p in then],
        "timeline": timeline,
        "search_today": describe(entry["countries"]),
        "note": "Record the place as it was named then, with today's name beside it. Records "
        "made then are usually filed under the old name and the old country or county.",
    }
    if not then:
        first = entry["periods"][0]["from"]
        out["summary"] = f"Our table for {entry['region']} starts in {first}."
    elif len(then) > 1:
        out["summary"] = (
            f"{year} was a year of change for {entry['region']}: it moved from "
            f"{then[0]['state']} to {then[-1]['state']}. Check the exact date of the record."
        )
    else:
        p = then[0]
        out["summary"] = (
            f"{town} in {year}: {p['state']}; {p['unit']}. A record of the time would say "
            f"“{_called(p['called'], town, entry)}”. Today: {today}."
        )
    return out
