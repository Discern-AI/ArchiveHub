"""Reading old dates (WP16 stage 4, ADR-060).

Worked out, not looked up: the calendar change, the old New Year, double dating, church
feasts and quarter days, regnal years, and a birth year from an age. Explanations of
the terms themselves come from the glossary (explain_term), which cites its sources.

Dates before Britain's change of calendar are given as they were written then (Julian),
with the year counted from 1 January, as genealogists usually record them; the
Gregorian equivalent is given beside them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

from .countries import countries_in, name_of
from .search_links import nations_in

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]  # fmt: skip

# Britain and its colonies: Wednesday 2 September 1752 (Julian) was followed by Thursday
# 14 September (Gregorian). England, Wales and Ireland started the year on 25 March until
# 1751; Scotland on 1 January from 1600.
BRITISH_CHANGE = date(1752, 9, 14)
GREGORIAN_ADOPTED = {
    "GB": ("1752-09-14", ""),
    "IE": ("1752-09-14", ""),
    "US": ("1752-09-14", "Where Britain ruled; Spanish, French and Dutch areas changed earlier."),
    "CA": ("1752-09-14", "Quebec under France changed in 1582."),
    "AU": ("1752-09-14", "Settled after the change."),
    "NZ": ("1752-09-14", "Settled after the change."),
    "FR": ("1582-12-20", ""),
    "ES": ("1582-10-15", ""),
    "PT": ("1582-10-15", ""),
    "IT": ("1582-10-15", "Most of Italy."),
    "PL": (
        "1582-10-15",
        "Areas later under Russia used the Julian calendar in civil records until 1918.",
    ),
    "BE": ("1582-12-25", "Dates varied by province."),
    "NL": (
        "1583-01-01",
        "Holland and the south changed in 1582–83; the northern and eastern provinces in 1700–01.",
    ),
    "DE": ("1700-03-01", "Catholic states changed in 1583–85, Protestant states in 1700."),
    "AT": ("1584-01-17", "Dates varied by region."),
    "CZ": ("1584-01-17", ""),
    "HU": ("1587-11-01", ""),
    "CH": ("1584-01-22", "Cantons changed between 1584 and 1812."),
    "DK": ("1700-03-01", ""),
    "NO": ("1700-03-01", ""),
    "SE": ("1753-03-01", ""),
    "FI": ("1753-03-01", ""),
    "RU": ("1918-02-14", "The Orthodox Church still uses the Julian calendar."),
    "UA": ("1918-02-16", ""),
    "BG": ("1916-04-14", ""),
    "RO": ("1919-04-14", ""),
    "RS": ("1919-01-28", ""),
    "GR": ("1923-03-01", ""),
    "TR": ("1926-01-01", ""),
}


# --- Calendar arithmetic ------------------------------------------------------------


def _jdn_gregorian(y: int, m: int, d: int) -> int:
    a = (14 - m) // 12
    yy, mm = y + 4800 - a, m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045


def _jdn_julian(y: int, m: int, d: int) -> int:
    a = (14 - m) // 12
    yy, mm = y + 4800 - a, m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - 32083


def _from_jdn(j: int, julian: bool) -> tuple[int, int, int]:
    if julian:
        c = j + 32082
        b = 0
    else:
        a = j + 32044
        b = (4 * a + 3) // 146097
        c = a - 146097 * b // 4
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    day = e - (153 * m + 2) // 5 + 1
    month = m + 3 - 12 * (m // 10)
    year = 100 * b + d - 4800 + m // 10
    return year, month, day


def julian_to_gregorian(y: int, m: int, d: int) -> date:
    return date(*_from_jdn(_jdn_julian(y, m, d), julian=False))


def gregorian_to_julian(g: date) -> tuple[int, int, int]:
    return _from_jdn(_jdn_gregorian(g.year, g.month, g.day), julian=True)


def easter(year: int, julian: bool) -> tuple[int, int]:
    """(month, day) of Easter Sunday in that calendar."""
    if julian:
        a, b, c = year % 4, year % 7, year % 19
        d = (19 * c + 15) % 30
        e = (2 * a + 4 * b - d + 34) % 7
        n = d + e + 114
        return n // 31, n % 31 + 1
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ll = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ll) // 451
    n = h + ll - 7 * m + 114
    return n // 31, n % 31 + 1


# --- Where the date was written --------------------------------------------------------


@dataclass
class Region:
    label: str
    british: bool  # changed in 1752
    lady_day_new_year: bool  # the year began on 25 March before 1752
    adopted: date | None = None
    note: str = ""


def region_for(place: str) -> Region:
    nations = nations_in(place or "")
    if "scotland" in nations:
        return Region("Scotland", True, False, BRITISH_CHANGE,
                      "Scotland began the year on 1 January from 1600.")  # fmt: skip
    codes = set(countries_in(place or ""))
    if not codes or codes & {"GB", "IE"}:
        label = "England and Wales" if not codes or "GB" in codes else "Ireland"
        note = "" if codes else "No country given, so English practice is assumed."
        return Region(label, True, True, BRITISH_CHANGE, note)
    for code in sorted(codes):
        if code in GREGORIAN_ADOPTED:
            when, note = GREGORIAN_ADOPTED[code]
            british = when == "1752-09-14"
            return Region(name_of(code), british, british and code == "US",
                          date.fromisoformat(when), note)  # fmt: skip
    return Region(", ".join(name_of(c) for c in sorted(codes)), False, False, None,
                  "We don't know when the Gregorian calendar was adopted there.")  # fmt: skip


# --- Parsing ------------------------------------------------------------------------

_MONTH_RX = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_DMY = re.compile(
    rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH_RX},?\s+(\d{{3,4}})(?:\s*/\s*(\d{{1,4}}))?",
    re.I,
)
_MDY = re.compile(
    rf"\b{_MONTH_RX}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{3,4}})(?:\s*/\s*(\d{{1,4}}))?", re.I
)
_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DOUBLE = re.compile(r"\b(\d{3,4})\s*/\s*(\d{1,4})\b")


def _month_no(word: str) -> int:
    return next(i for i, m in enumerate(MONTHS, 1) if m.startswith(word.lower()[:3]))


def _second_year(first: int, tail: str) -> int:
    """'1723/4' → 1724; '1699/700' → 1700; '1699/1700' → 1700."""
    full = int(str(first)[: len(str(first)) - len(tail)] + tail)
    return full if full > first else full + 10 ** len(tail)


def _fmt(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1].title()} {d.year}"


def _fmt_julian(y: int, m: int, d: int) -> str:
    return f"{d} {MONTHS[m - 1].title()} {y}"


def read_day(text: str, place: str = "") -> dict | None:
    """A day, month and year (with or without a double year) read for its place."""
    region = region_for(place)
    m = _DMY.search(text)
    if m:
        day, month, year, tail = int(m.group(1)), _month_no(m.group(2)), int(m.group(3)), m.group(4)
    elif m := _MDY.search(text):
        month, day, year, tail = _month_no(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
    elif m := _ISO.search(text):
        year, month, day, tail = int(m.group(1)), int(m.group(2)), int(m.group(3)), None
    else:
        return None
    notes: list[str] = []
    written_year = year
    if tail:
        year = _second_year(year, tail)
        notes.append(
            f"Double dated: {written_year} by the old reckoning (the year began on 25 March) "
            f"and {year} by ours. Record it as {day} {MONTHS[month - 1].title()} {written_year}/"
            f"{str(year)[-len(tail) :]}, or {year} if you use one year."
        )
    elif region.lady_day_new_year and year < 1752 and (month < 3 or (month == 3 and day < 25)):
        notes.append(
            f"Before 1752 the year began on 25 March in {region.label}, so a date between "
            f"1 January and 24 March written as {year} may be {year + 1} by our reckoning. "
            "Check whether the record's neighbouring entries change year at 1 January or "
            "25 March."
        )
    try:
        written = date(year, month, day) if (month, day) != (2, 29) else None
    except ValueError:
        return None
    out: dict = {"kind": "day", "region": region.label, "notes": notes}
    julian = False
    if region.adopted and (year, month, day) < (region.adopted.year, region.adopted.month,
                                                region.adopted.day):  # fmt: skip
        julian = True
    if region.adopted is None:
        out["as_written"] = _fmt_julian(year, month, day)
        notes.append("Whether this date is Julian or Gregorian depends on the place and year.")
    elif julian:
        g = julian_to_gregorian(year, month, day)
        out["as_written"] = _fmt_julian(year, month, day) + " (Julian, old style)"
        out["gregorian"] = _fmt(g)
        gap = _jdn_julian(year, month, day) - _jdn_gregorian(year, month, day)
        notes.append(
            f"{region.label} used the Julian calendar then; the same day in today's calendar "
            f"was {_fmt(g)} ({gap} days later). Genealogists usually record the date as "
            "written."
        )
    else:
        out["as_written"] = _fmt(written) if written else _fmt_julian(year, month, day)
    if region.note:
        notes.append(region.note)
    out["year"] = year
    return out


# --- Feasts and quarter days ---------------------------------------------------------

FIXED_FEASTS = {
    "lady day": ((3, 25), "Lady Day (the Annunciation), a quarter day"),
    "annunciation": ((3, 25), "Lady Day (the Annunciation), a quarter day"),
    "midsummer": ((6, 24), "Midsummer Day (St John the Baptist), a quarter day"),
    "st john the baptist": ((6, 24), "Midsummer Day (St John the Baptist), a quarter day"),
    "michaelmas": ((9, 29), "Michaelmas (St Michael and All Angels), a quarter day"),
    "st michael": ((9, 29), "Michaelmas (St Michael and All Angels), a quarter day"),
    "christmas": ((12, 25), "Christmas Day, a quarter day"),
    "candlemas": ((2, 2), "Candlemas (the Purification), a Scottish term day"),
    "lammas": ((8, 1), "Lammas, a Scottish term day"),
    "martinmas": ((11, 11), "Martinmas (St Martin), a Scottish term day"),
    "all saints": ((11, 1), "All Saints (All Hallows)"),
    "all hallows": ((11, 1), "All Saints (All Hallows)"),
    "epiphany": ((1, 6), "Epiphany (Twelfth Day)"),
    "twelfth day": ((1, 6), "Epiphany (Twelfth Day)"),
    "st thomas": ((12, 21), "St Thomas the Apostle"),
    "st andrew": ((11, 30), "St Andrew"),
    "st george": ((4, 23), "St George"),
    "st david": ((3, 1), "St David"),
    "st patrick": ((3, 17), "St Patrick"),
    "old lady day": ((4, 6), "Old Lady Day (25 March, old style), used for rents after 1752"),
    "old michaelmas": ((10, 11), "Old Michaelmas (29 September, old style), used after 1752"),
}
MOVABLE_FEASTS = {
    "shrove tuesday": (-47, "Shrove Tuesday"),
    "ash wednesday": (-46, "Ash Wednesday"),
    "palm sunday": (-7, "Palm Sunday"),
    "good friday": (-2, "Good Friday"),
    "easter": (0, "Easter Day"),
    "low sunday": (7, "Low Sunday"),
    "rogation sunday": (35, "Rogation Sunday"),
    "ascension": (39, "Ascension Day (Holy Thursday)"),
    "holy thursday": (39, "Ascension Day (Holy Thursday)"),
    "whit sunday": (49, "Whit Sunday (Pentecost)"),
    "whitsunday": (49, "Whit Sunday (Pentecost)"),
    "whitsun": (49, "Whit Sunday (Pentecost)"),
    "pentecost": (49, "Whit Sunday (Pentecost)"),
    "whit monday": (50, "Whit Monday"),
    "trinity sunday": (56, "Trinity Sunday"),
    "corpus christi": (60, "Corpus Christi"),
}
_FEAST_NAMES = sorted([*FIXED_FEASTS, *MOVABLE_FEASTS], key=len, reverse=True)
_FEAST = re.compile(
    r"\b("
    + "|".join(re.escape(n) for n in _FEAST_NAMES)
    + r")(?:'s)?(?:\s+day)?\b[^0-9]{0,20}(\d{3,4})",
    re.I,
)


def read_feast(text: str, place: str = "") -> dict | None:
    m = _FEAST.search(text)
    if not m:
        return None
    name, year = m.group(1).lower(), int(m.group(2))
    region = region_for(place)
    julian = bool(region.adopted and date(year, 12, 31) < region.adopted) or (
        region.british and year < 1752
    )
    notes = []
    if name in FIXED_FEASTS:
        (month, day), label = FIXED_FEASTS[name]
        if name in ("old lady day", "old michaelmas") and year < 1753:
            notes.append("“Old” feast days were only used after the 1752 calendar change.")
    else:
        offset, label = MOVABLE_FEASTS[name]
        em, ed = easter(year, julian)
        if julian:
            j = _jdn_julian(year, em, ed) + offset
            year, month, day = _from_jdn(j, julian=True)
        else:
            d = date(year, em, ed) + timedelta(days=offset)
            month, day = d.month, d.day
        notes.append(
            f"Easter moves each year; in {year} it fell on this day."
            if offset == 0
            else f"{label} moves with Easter; in {year} it fell on this day."
        )
    if region.british and name in ("lady day", "annunciation") and year < 1752:
        notes.append("Lady Day was also the first day of the year in England and Wales "
                     "until 1752.")  # fmt: skip
    if julian:
        g = julian_to_gregorian(year, month, day)
        as_written = _fmt_julian(year, month, day) + " (Julian, old style)"
        gregorian = _fmt(g)
    else:
        as_written, gregorian = _fmt(date(year, month, day)), None
    out = {"kind": "feast", "feast": label, "as_written": as_written, "year": year,
           "region": region.label, "notes": notes}  # fmt: skip
    if gregorian:
        out["gregorian"] = gregorian
    return out


# --- Regnal years ---------------------------------------------------------------------

# Accession (the day regnal years were counted from) and the last day of the reign, as
# written at the time (Julian before 1752). Source: C. R. Cheney, ed. M. Jones,
# A Handbook of Dates for Students of British History (Cambridge, 2000).
MONARCHS = [
    ("Henry III", ("henry", 3), "1216-10-28", "1272-11-16", ""),
    ("Edward I", ("edward", 1), "1272-11-20", "1307-07-07", ""),
    ("Edward II", ("edward", 2), "1307-07-08", "1327-01-20", ""),
    ("Edward III", ("edward", 3), "1327-01-25", "1377-06-21", ""),
    ("Richard II", ("richard", 2), "1377-06-22", "1399-09-29", ""),
    ("Henry IV", ("henry", 4), "1399-09-30", "1413-03-20", ""),
    ("Henry V", ("henry", 5), "1413-03-21", "1422-08-31", ""),
    (
        "Henry VI",
        ("henry", 6),
        "1422-09-01",
        "1461-03-04",
        "His restoration of 1470–71 was counted as his 49th year.",
    ),
    ("Edward IV", ("edward", 4), "1461-03-04", "1483-04-09", ""),
    ("Edward V", ("edward", 5), "1483-04-09", "1483-06-25", ""),
    ("Richard III", ("richard", 3), "1483-06-26", "1485-08-22", ""),
    ("Henry VII", ("henry", 7), "1485-08-22", "1509-04-21", ""),
    ("Henry VIII", ("henry", 8), "1509-04-22", "1547-01-28", ""),
    ("Edward VI", ("edward", 6), "1547-01-28", "1553-07-06", ""),
    (
        "Mary",
        ("mary", 1),
        "1553-07-06",
        "1554-07-24",
        "From 25 July 1554 documents were dated by the years of Philip and Mary together.",
    ),
    ("Elizabeth I", ("elizabeth", 1), "1558-11-17", "1603-03-24", ""),
    ("James I", ("james", 1), "1603-03-24", "1625-03-27", "James VI of Scotland."),
    ("Charles I", ("charles", 1), "1625-03-27", "1649-01-30", ""),
    (
        "Charles II",
        ("charles", 2),
        "1649-01-30",
        "1685-02-06",
        "Counted from his father's death, although he was restored only in May 1660 "
        "(his 12th year).",
    ),
    ("James II", ("james", 2), "1685-02-06", "1688-12-11", ""),
    (
        "William and Mary",
        ("william", 3),
        "1689-02-13",
        "1702-03-08",
        "Mary died in December 1694; William's years carried on from the same day.",
    ),
    ("Anne", ("anne", 1), "1702-03-08", "1714-08-01", ""),
    ("George I", ("george", 1), "1714-08-01", "1727-06-11", ""),
    (
        "George II",
        ("george", 2),
        "1727-06-11",
        "1760-10-25",
        "After the 1752 calendar change his years began on 22 June.",
    ),
    ("George III", ("george", 3), "1760-10-25", "1820-01-29", ""),
    ("George IV", ("george", 4), "1820-01-29", "1830-06-26", ""),
    ("William IV", ("william", 4), "1830-06-26", "1837-06-20", ""),
    ("Victoria", ("victoria", 1), "1837-06-20", "1901-01-22", ""),
    ("Edward VII", ("edward", 7), "1901-01-22", "1910-05-06", ""),
    ("George V", ("george", 5), "1910-05-06", "1936-01-20", ""),
    ("Edward VIII", ("edward", 8), "1936-01-20", "1936-12-11", ""),
    ("George VI", ("george", 6), "1936-12-11", "1952-02-06", ""),
    ("Elizabeth II", ("elizabeth", 2), "1952-02-06", "2022-09-08", ""),
    ("Charles III", ("charles", 3), "2022-09-08", None, ""),
]
_ALIASES = {
    "hen": "henry", "henr": "henry", "henricus": "henry", "edw": "edward", "edwardus": "edward",
    "ric": "richard", "ricardus": "richard", "eliz": "elizabeth", "elizabethae": "elizabeth",
    "jac": "james", "jacobi": "james", "jacobus": "james", "car": "charles", "caroli": "charles",
    "carolus": "charles", "will": "william", "wm": "william", "gul": "william",
    "gulielmi": "william", "geo": "george", "georgii": "george", "vic": "victoria",
    "vict": "victoria", "victoriae": "victoria", "annae": "anne", "phil": "mary",
}  # fmt: skip
_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
_UNITS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth"]
_TEENS = ["tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth",
          "sixteenth", "seventeenth", "eighteenth", "nineteenth"]  # fmt: skip
_TENS = {"twent": 20, "thirt": 30, "fort": 40, "fift": 50, "sixt": 60, "sevent": 70}
_ORDINAL_WORDS: dict[str, int] = {w: i for i, w in enumerate(_UNITS, 1)}
_ORDINAL_WORDS.update({w: i for i, w in enumerate(_TEENS, 10)})
for _stem, _n in _TENS.items():
    _ORDINAL_WORDS[f"{_stem}ieth"] = _n
    for _i, _w in enumerate(_UNITS, 1):
        _ORDINAL_WORDS[f"{_stem}y-{_w}"] = _n + _i
        _ORDINAL_WORDS[f"{_stem}y {_w}"] = _n + _i


def _roman(s: str) -> int | None:
    s = s.lower()
    if not s or any(c not in _ROMAN for c in s):
        return None
    total = 0
    for i, c in enumerate(s):
        v = _ROMAN[c]
        total += -v if i + 1 < len(s) and _ROMAN[s[i + 1]] > v else v
    return total


def _number(s: str) -> int | None:
    s = s.lower().strip().rstrip(".")
    if s.isdigit():
        return int(s)
    if s in _ORDINAL_WORDS:
        return _ORDINAL_WORDS[s]
    m = re.fullmatch(r"(\d+)(st|nd|rd|th)", s)
    if m:
        return int(m.group(1))
    return _roman(s)


_REGNAL = re.compile(
    r"\b(?:in\s+)?(?:the\s+)?(?P<n>\d{1,2}(?:st|nd|rd|th)?|[ivxl]+|"
    + "|".join(sorted(_ORDINAL_WORDS, key=len, reverse=True)).replace(" ", r"\s")
    + r")\.?\s+(?:year\s+(?:of\s+(?:the\s+)?(?:reign\s+of\s+)?)?"
    r"(?:(?:king|queen|our\s+sovereign\s+lord|lady)\s+)*)?"
    r"(?P<who>[a-z]+)\.?(?:\s+(?:the\s+)?(?P<ord>[ivx]+|first|second|third|fourth|fifth|"
    r"sixth|seventh|eighth)\b)?",
    re.I,
)
_ORD = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6,
        "seventh": 7, "eighth": 8}  # fmt: skip


def _anniversary(start: date, years: int) -> date:
    try:
        return start.replace(year=start.year + years)
    except ValueError:  # 29 February
        return start.replace(year=start.year + years, day=28)


def regnal_range(name: str, n: int) -> dict | None:
    m = next((x for x in MONARCHS if x[0] == name), None)
    if m is None:
        return None
    label, _, start_s, end_s, note = m
    start = date.fromisoformat(start_s)
    end = date.fromisoformat(end_s) if end_s else None
    first = _anniversary(start, n - 1)
    last = _anniversary(start, n) - timedelta(days=1)
    # George II: after the calendar change his years began eleven days later.
    if first >= date(1752, 9, 14) and start < date(1752, 9, 2):
        first += timedelta(days=11)
    if last >= date(1752, 9, 14) and start < date(1752, 9, 2):
        last += timedelta(days=11)
    if end and first > end:
        return {"monarch": label, "year": n, "error": f"{label}'s reign had no year {n}."}
    if end and last > end:
        last = end
    return {
        "monarch": label,
        "year": n,
        "from": _fmt(first),
        "to": _fmt(last),
        "from_iso": first.isoformat(),
        "to_iso": last.isoformat(),
        "note": note,
    }


def read_regnal(text: str) -> dict | None:
    for m in _REGNAL.finditer(text):
        n = _number(m.group("n").replace("\n", " "))
        who = m.group("who").lower()
        who = _ALIASES.get(who, who)
        if not n or who not in {x[1][0] for x in MONARCHS}:
            continue
        ord_text = (m.group("ord") or "").lower()
        ordinal = _ORD.get(ord_text) or _roman(ord_text) if ord_text else None
        candidates = [x for x in MONARCHS if x[1][0] == who and (not ordinal or x[1][1] == ordinal)]
        if not ordinal and who == "elizabeth":
            candidates = [x for x in candidates if x[0] == "Elizabeth I"]
        ranges = [r for r in (regnal_range(x[0], n) for x in candidates) if r and "error" not in r]
        if not ranges:
            continue
        notes = ["Regnal years ran from the day the reign began, so one covers parts of two "
                 "calendar years. Dates before 1752 are as written then (old style)."]  # fmt: skip
        if len(ranges) > 1:
            notes.append("The record doesn't say which monarch of that name; each is shown.")
        return {"kind": "regnal", "readings": ranges, "notes": notes}
    return None


# --- A birth year from an age ---------------------------------------------------------


def birth_from_age(age: int, on: date | None = None, year: int | None = None,
                   record: str = "") -> dict:  # fmt: skip
    """The range a birth falls in, for someone said to be `age` on a date (or in a year)."""
    if age < 0 or age > 120:
        raise ValueError("Give an age between 0 and 120.")
    notes = []
    rounded = "1841" in record and age >= 15
    if on:
        earliest = _anniversary(on, -(age + 1)) + timedelta(days=1)
        latest = _anniversary(on, -age)
        if rounded:
            earliest = _anniversary(on, -(age + 5)) + timedelta(days=1)
        text = f"between {_fmt(earliest)} and {_fmt(latest)}"
        lo, hi = earliest.year, latest.year
    elif year:
        lo, hi = year - age - 1 - (4 if rounded else 0), year - age
        text = f"in {lo}–{hi}"
    else:
        raise ValueError("Give the date or year of the record.")
    if rounded:
        notes.append("The 1841 census rounded adults' ages down to a multiple of 5, so the "
                     "real age may be up to 4 years more.")  # fmt: skip
    notes.append("Ages in records were often wrong, especially for older people; treat "
                 "this as a guide and allow a few years either way.")  # fmt: skip
    return {"kind": "age", "born": text, "year_from": lo, "year_to": hi, "notes": notes}


# --- Everything ---------------------------------------------------------------------


def read_date(text: str, place: str = "") -> dict:
    """Every reading we can make of an old date, with notes."""
    text = (text or "").strip()[:300]
    readings = [r for r in (read_regnal(text), read_feast(text, place), read_day(text, place)) if r]
    if not readings and (m := _DOUBLE.search(text)):
        first, second = int(m.group(1)), _second_year(int(m.group(1)), m.group(2))
        readings.append({
            "kind": "double",
            "year": second,
            "as_written": m.group(0),
            "notes": [f"Double dated: {first} by the old reckoning (the year began on 25 "
                      f"March) and {second} by ours. It falls between 1 January and 24 March "
                      f"{second}."],
        })  # fmt: skip
    return {
        "text": text,
        "readings": readings,
        "note": None
        if readings
        else "We couldn't read a date in that. Try a form like "
        "“10 Feb 1723/4”, “Michaelmas 1730” or “5 Geo. III”.",
    }
