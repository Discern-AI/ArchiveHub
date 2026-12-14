"""Turn two MIT-licensed source catalogues into source-directory entries (WP16, ADR-057).

Reads (never runs) genealogy-mcp's sources.json and genealogy-research's two source tables
from local clones. Writes history/data/sources_world.json and adds countries, search links
and search advice to matching entries already in history/data/sources.json. Our own checks
are never overwritten. Notices: history/data/THIRD_PARTY.md. Run it through
`manage.py convert_source_catalogues <folder with both clones>`, then review the diff.
"""

import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

from history.countries import NAMES as COUNTRY_NAMES
from history.countries import countries_in

API = Path(__file__).resolve().parents[1]
CLONES = Path(".")
GMCP = SLIDAY = Path(".")

GMCP_ORIGIN = (
    "genealogy-mcp source catalogue by Igor Melnikov (MIT), "
    "github.com/igormel81/genealogy-mcp, a9d7d19, 2026-12-08"
)
SLIDAY_ORIGIN = (
    "genealogy-research source tables by Stas Kulesh (MIT), "
    "github.com/sliday/genealogy-research, eefc648, 2026-12-07"
)
CHECKED_NOTE = "Listed from another project's catalogue; we haven't read its terms yet."

RECORDS = {
    "church": "church registers", "catalogs": "archive catalogues", "vital": "civil registration",
    "census": "censuses", "books": "books", "directories": "directories",
    "newspapers": "newspapers", "military": "military records", "revision": "revision lists",
    "emigration": "migration", "trees": "family trees", "places": "places",
    "confession": "confession lists", "deportation": "deportation records",
    "repression": "repression records", "scans": "record images", "graves": "graves and memorials",
    "clergy": "clergy", "forums": "forums", "household": "household books",
    "holocaust": "Holocaust records", "maps": "maps", "nobility": "nobility",
    "forced_labour": "forced labour", "displaced": "displaced persons",
}  # fmt: skip
COST = {
    "free": "free",
    "free_account": "free",
    "mixed": "mixed",
    "paid": "paid",
    "request": "unknown",
}
ACCESS_NOTE = {
    "free_account": "Free, with an account.",
    "request": "Records by request to the archive.",
}

NAMES = {**COUNTRY_NAMES, "*": "Worldwide"}
TLD = {"uk": "GB", "gov": "US", "wales": "GB", "scot": "GB", "cymru": "GB"}

# Search links we opened in a browser and saw return results (2026-12-14).
EXTRA_SEARCH: dict[str, str] = {
    "wikitree": "https://www.wikitree.com/index.php?title=Special:SearchPerson&wpFirst={given}&wpLast={surname}",
    "openarchieven": "https://www.openarchieven.nl/search.php?lang=en&name={q}",
    "the-gazette": "https://www.thegazette.co.uk/all-notices/notice?text={q}",
}
# Connected live from ArchiveHub (WP16): terms and API pages read 2026-12-14.
LIVE = {
    "openarchieven": {
        "licence": "Per dataset: mostly CC0 1.0, some CC BY-SA 4.0",
        "conditions": "Free API, 4 requests a second per address, descriptive User-Agent asked. "
        "We show records at least 100 years old and link to the record page.",
        "storage_policy": "reference_only",
        "plan": "Connected as Open Archives (live).",
    },
    "wikitree": {
        "licence": "Member-written profiles; WikiTree's terms apply",
        "conditions": "Read-only API for public profiles; applications name themselves with an "
        "appId. We show people who have died, as leads, with a link to the profile.",
        "storage_policy": "reference_only",
        "plan": "Connected as WikiTree (live). A shared tree: a lead to records, never proof.",
    },
    "internet-archive": {
        "conditions": "Public search API; automated tools must identify themselves and respect "
        "rate limits. Catalogue details shown; each item carries its own rights.",
        "storage_policy": "metadata_only",
        "plan": "Connected as Internet Archive books and texts (live), plus a full-text "
        "search link.",
        "how_to_search": "Search the catalogue here, or use the search link to search inside "
        "the books' text. Old print is read imperfectly: also try a short, unusual part of a "
        "name or place.",
    },
}

# Entries that are the same thing as one of ours under another address.
SAME = {"familysearch": "familysearch"}
# Countries set by hand where the tables' sections and web addresses mislead.
COUNTRIES = {
    "registry-of-deeds-index-project": ["IE", "GB"],
    "jersey-heritage-archives": ["JE", "GB"],
    "jersey-heritage-family-history-catalogue": ["JE", "GB"],
    "proni": ["GB", "IE"],
    "proni-name-search-databases": ["GB", "IE"],
    "michiganology-vital-records": ["US"],
    "usgenweb-state-county-projects": ["US"],
    "reclaim-the-records": ["US"],
    "priaulx-library-guernsey": ["GG", "GB"],
}


def host(url: str) -> str:
    return (urlparse(url or "").hostname or "").removeprefix("www.")


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", text)).strip("-")[:70]


def plain(md: str) -> str:
    md = re.sub(r"\[(\d+)\]", "", md)  # footnote marks
    md = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)  # links
    md = md.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", md).strip(" .") + ("." if md.strip() else "")


def coverage(codes: list[str]) -> str:
    return ", ".join(NAMES.get(c, c) for c in codes)[:200]


def from_tld(url: str) -> list[str]:
    tld = host(url).rsplit(".", 1)[-1]
    if tld in TLD:
        return [TLD[tld]]
    code = tld.upper()
    return [code] if code in NAMES and code != "*" else []


DEMONYMS = {
    "greek": "GR",
    "cypriot": "CY",
    "cyprus": "CY",
    "ottoman": "TR",
    "turkish": "TR",
    "swedish": "SE",
    "danish": "DK",
    "norwegian": "NO",
    "finnish": "FI",
    "dutch": "NL",
    "flemish": "BE",
    "catalonia": "ES",
    "basque": "ES",
    "czech": "CZ",
    "slovak": "SK",
    "hungarian": "HU",
    "croatian": "HR",
    "slovenian": "SI",
    "serbian": "RS",
    "bulgarian": "BG",
    "romanian": "RO",
    "polish": "PL",
    "german": "DE",
    "austrian": "AT",
    "swiss": "CH",
    "italian": "IT",
    "spanish": "ES",
    "portuguese": "PT",
    "icelandic": "IS",
    "irish": "IE",
    "scottish": "GB",
    "welsh": "GB",
    "manx": "IM",
    "armenian": "AM",
}


def by_name(name: str, allowed: list[str] | None) -> list[str]:
    """Countries a source's own name gives, kept to its section's countries when it has them."""
    codes = countries_in(name.replace("(", ",").replace(")", ","))
    low = name.lower()
    codes += [c for w, c in DEMONYMS.items() if re.search(rf"\b{w}\b", low) and c not in codes]
    if allowed and allowed != ["*"]:
        codes = [c for c in codes if c in allowed]
    return codes


# --- genealogy-mcp -----------------------------------------------------------------------


def gmcp_entries() -> list[dict]:
    out = []
    for s in json.loads(GMCP.read_text(encoding="utf-8")):
        years = s.get("years") or [None, None]
        known = s.get("coverage_known", True) is not False
        note = ACCESS_NOTE.get(s["access"], "")
        description = s["about"].strip()
        if s.get("availability_note"):
            description += f" Note from the catalogue: {s['availability_note'].strip()}"
        out.append(
            {
                "key": slug(s["id"]),
                "name": s["name"],
                "kind": "archive" if s["access"] == "request" else "database",
                "holder": "",
                "url": s.get("url") or "",
                "description": description,
                "coverage_area": coverage(s["countries"]),
                "countries": s["countries"],
                "period_from": years[0] if known else None,
                "period_to": years[1] if known else None,
                "record_types": [RECORDS.get(r, r.replace("_", " ")) for r in s["records"]],
                "tags": ["genealogy"],
                "access_type": "external_only",
                "cost": COST[s["access"]],
                "licence": "",
                "conditions": " ".join(x for x in (note, CHECKED_NOTE) if x),
                "storage_policy": "reference_only",
                "status_label": "external_only",
                "tier": "C",
                "review_status": "not_checked",
                "plan": "Link out, with a search link where the site takes one.",
                "last_checked": None,
                "how_to_search": s.get("how", "").strip(),
                "search_url": s.get("search") or "",
                "origin": GMCP_ORIGIN,
            }
        )
    return out


# --- genealogy-research tables -------------------------------------------------------------

ROW = re.compile(r"^\|\s*\*\*(?P<name>.+?)\*\*\s*(?:—|-)\s*(?P<rest>.*)$")
URL = re.compile(r"https?://[^\s;|)]+")

UK_SECTIONS = {
    "England and Wales": ["GB"], "Scotland": ["GB"], "Wales-specific layers": ["GB"],
    "Isle of Man and Channel Islands": ["IM", "JE", "GG", "GB"],
    "Republic of Ireland and all-island sources": ["IE"],
    "Northern Ireland": ["GB", "IE"],
}  # fmt: skip
WORLD_SECTIONS = {
    "European name indexes": ["*"], "Poland": ["PL"], "France": ["FR"],
    "Belgium, Luxembourg, Netherlands, and Switzerland": ["BE", "LU", "NL", "CH"],
    "Germany, Austria, and German-speaking Switzerland": ["DE"],
    "Italy, Spain, Portugal, and Latin America": ["IT", "ES", "PT", "MX", "AR", "BR", "CL"],
    "Scandinavia and the Baltics": ["SE", "NO", "DK", "FI", "IS", "EE", "LV", "LT"],
    "Central, Eastern, and Southeastern Europe": ["CZ", "SK", "HU", "RO", "BG", "HR", "SI", "RS",
                                                  "GR", "CY", "TR"],
    "United Kingdom, Ireland, Isle of Man, and Channel Islands": ["GB", "IE", "IM", "JE", "GG"],
    "United States, Canada, Australia, and New Zealand local routing": ["US", "CA", "AU", "NZ"],
}  # fmt: skip


def section_codes(heading: str, table: dict) -> tuple[bool, list[str] | None]:
    for start, codes in table.items():
        if heading.startswith(start):
            return True, codes
    return False, None


def cost_from(text: str) -> str:
    low = text.lower()
    paid = any(w in low for w in ("subscription", "paid", "pay-per-view", "fee", "credits"))
    free = "free" in low
    return "mixed" if paid and free else "paid" if paid else "free" if free else "unknown"


def sliday_entries(path: Path, sections: dict, uk: bool) -> list[dict]:
    out = []
    current: list[str] | None = None
    wanted = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            heading = line.lstrip("# ").strip()
            wanted, current = section_codes(heading, sections)
            continue
        m = ROW.match(line)
        if not (wanted and m):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        urls = URL.findall(m.group("rest").split("|")[0])
        if not urls:
            continue
        url = urls[0].rstrip(".,")
        name = re.sub(r"\s+", " ", m.group("name")).strip()
        if uk:
            # These sections were written per jurisdiction: trust them over web addresses.
            codes = by_name(name, None) or current or from_tld(url) or ["*"]
        else:
            codes = by_name(name, current) or from_tld(url) or current or ["*"]
        if uk:
            records, access, role, words = (cells + [""] * 5)[1:5]
            description = plain(records)
            how = " ".join(
                x for x in (plain(role), f"Search words: {plain(words)}" if words else "") if x
            )
            access_text = plain(access)
        else:
            scope, access = (cells + [""] * 3)[1:3]
            description, how, access_text = plain(scope), plain(access), plain(access)
        out.append(
            {
                "key": slug(name),
                "name": name[:200],
                "kind": "database",
                "holder": "",
                "url": url,
                "description": description,
                "coverage_area": coverage(codes),
                "countries": codes,
                "period_from": None,
                "period_to": None,
                "record_types": [],
                "tags": ["genealogy"],
                "access_type": "external_only",
                "cost": cost_from(access_text),
                "licence": "",
                "conditions": " ".join(x for x in (access_text if uk else "", CHECKED_NOTE) if x),
                "storage_policy": "reference_only",
                "status_label": "external_only",
                "tier": "C",
                "review_status": "not_checked",
                "plan": "Link out.",
                "last_checked": None,
                "how_to_search": how,
                "search_url": "",
                "origin": SLIDAY_ORIGIN,
            }
        )
    return out


# --- Merge ---------------------------------------------------------------------------------

OUR_COVERAGE = [
    ("worldwide", ["*"]), ("english-speaking", ["*"]), ("mostly english", ["*"]),
    ("europe", ["*"]), ("uk and ireland", ["GB", "IE"]), ("britain and ireland", ["GB", "IE"]),
    ("northern ireland", ["GB", "IE"]), ("ireland", ["IE"]), ("uk", ["GB"]),
    ("england", ["GB"]), ("britain", ["GB"]), ("scotland", ["GB"]), ("wales", ["GB"]),
    ("london", ["GB"]), ("berkshire", ["GB"]), ("newbury", ["GB"]), ("oxford", ["GB"]),
    ("cambridge", ["GB"]), ("english", ["GB"]), ("united states", ["US"]),
    ("australia", ["AU"]), ("new zealand", ["NZ"]),
]  # fmt: skip


def our_countries(area: str) -> list[str]:
    low = (area or "").lower()
    codes: list[str] = []
    for word, cs in OUR_COVERAGE:
        if word in low:
            codes += [c for c in cs if c not in codes]
            if word in ("worldwide",):
                break
    if "worldwide" in low and "*" not in codes:
        codes.insert(0, "*")
    return codes


def main(clones: Path) -> int:
    global CLONES, GMCP, SLIDAY
    CLONES = clones
    GMCP = CLONES / "genealogy-mcp/src/genealogy_mcp/data/sources.json"
    SLIDAY = CLONES / "genealogy-research/references"
    ours_path = API / "history/data/sources.json"
    ours = json.loads(ours_path.read_text(encoding="utf-8"))
    by_host: dict[str, dict] = {}
    for o in ours:
        o.setdefault("countries", our_countries(o.get("coverage_area", "")))
        o.setdefault("how_to_search", "")
        o.setdefault("search_url", "")
        o.setdefault("origin", "")
        if o.get("url"):
            by_host.setdefault(host(o["url"]) + urlparse(o["url"]).path.rstrip("/"), o)
            by_host.setdefault(host(o["url"]), o)
    keys = {o["key"] for o in ours}

    new: list[dict] = []
    merged = []
    seen_urls: set[str] = set()
    for entry in (
        gmcp_entries()
        + sliday_entries(SLIDAY / "uk-ireland-local-sources.md", UK_SECTIONS, uk=True)
        + sliday_entries(SLIDAY / "local-databases-by-country.md", WORLD_SECTIONS, uk=False)
    ):
        h = host(entry["url"])
        exact = h + urlparse(entry["url"]).path.rstrip("/")
        mine = SAME.get(entry["key"]) and next(o for o in ours if o["key"] == SAME[entry["key"]])
        mine = (
            mine
            or by_host.get(exact)
            or (by_host.get(h) if urlparse(entry["url"]).path in ("", "/") else None)
        )
        if mine is not None:
            # The same site we already list: add what we lacked, never overwrite our checks.
            for field in ("how_to_search", "search_url"):
                if entry[field] and not mine.get(field):
                    mine[field] = entry[field]
            for c in entry["countries"]:
                if c not in mine["countries"]:
                    mine["countries"].append(c)
            merged.append((entry["name"], mine["key"]))
            continue
        url_key = entry["url"].rstrip("/").lower().replace("http://", "https://")
        if url_key in seen_urls:
            continue
        seen_urls.add(url_key)
        key = entry["key"] or slug(h)
        base, n = key, 2
        while key in keys:
            key, n = f"{base}-{n}", n + 1
        keys.add(key)
        entry["key"] = key
        entry["countries"] = COUNTRIES.get(key, entry["countries"])
        entry["coverage_area"] = coverage(entry["countries"])
        new.append(entry)

    for entry in ours + new:
        if entry["key"] in LIVE:
            entry.update(LIVE[entry["key"]])
            entry.pop("_how", None)
            entry.update(
                access_type="live_api",
                status_label="confirmed_live_api",
                review_status="page_read",
                last_checked="2026-12-14",
            )
        if EXTRA_SEARCH.get(entry["key"]) and not entry.get("search_url"):
            entry["search_url"] = EXTRA_SEARCH[entry["key"]]

    ours_path.write_text(json.dumps(ours, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (API / "history/data/sources_world.json").write_text(
        json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return len(new)
