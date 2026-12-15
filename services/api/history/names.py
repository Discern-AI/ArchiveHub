# ruff: noqa: E501  (the Daitch–Mokotoff rule table keeps the layout of its source)
"""Name variants (WP16 stage 4, ADR-060): the spellings and forms a name may take in
old records, and the phonetic codes indexes use to group them.

- Soundex (the American census code) and Daitch–Mokotoff Soundex (JewishGen and many
  Central and Eastern European indexes). The Daitch–Mokotoff rule table is adapted from
  genealogy-mcp by Igor Melnikov (MIT licence; notice in data/THIRD_PARTY.md).
- Latin forms of English first names as parish registers wrote them, pet names and the
  clerks' abbreviations (Wm, Jno, Thos).
- Surname spellings to try, made by common English spelling changes. They're
  suggestions, not a complete list.
"""

from __future__ import annotations

import re
import unicodedata

# --- Soundex -------------------------------------------------------------------------

_SOUNDEX = {**dict.fromkeys("bfpv", "1"), **dict.fromkeys("cgjkqsxz", "2"),
            **dict.fromkeys("dt", "3"), "l": "4", **dict.fromkeys("mn", "5"), "r": "6"}  # fmt: skip


def _ascii(name: str) -> str:
    s = name.lower().translate(str.maketrans({"ł": "l", "ß": "s", "ø": "o", "æ": "e", "œ": "e"}))
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", s)


def soundex(name: str) -> str:
    """American Soundex: 'Robert' and 'Rupert' are R163; H and W don't separate letters
    with the same code."""
    s = _ascii(name)
    if not s:
        return ""
    out, last = s[0].upper(), _SOUNDEX.get(s[0], "")
    for c in s[1:]:
        code = _SOUNDEX.get(c, "")
        if code and code != last:
            out += code
        if c not in "hw":
            last = code
    return (out + "000")[:4]


# --- Daitch–Mokotoff ---------------------------------------------------------------------

# rule → (at the start of a name, before a vowel, elsewhere); "|" separates the
# alternatives where letters can sound two ways, "" = not coded.
RULES = {
    "a": ("0", "", ""), "ai": ("0", "1", ""), "aj": ("0", "1", ""), "ay": ("0", "1", ""), "au": ("0", "7", ""),
    "e": ("0", "", ""), "ei": ("0", "1", ""), "ej": ("0", "1", ""), "ey": ("0", "1", ""), "eu": ("1", "1", ""),
    "i": ("0", "", ""), "ia": ("1", "", ""), "ie": ("1", "", ""), "io": ("1", "", ""), "iu": ("1", "", ""),
    "o": ("0", "", ""), "oi": ("0", "1", ""), "oj": ("0", "1", ""), "oy": ("0", "1", ""),
    "u": ("0", "", ""), "ue": ("0", "", ""), "ui": ("0", "1", ""), "uj": ("0", "1", ""), "uy": ("0", "1", ""),
    "y": ("1", "", ""), "j": ("1|4", "|4", "|4"),
    "b": ("7", "7", "7"), "c": ("5|4", "5|4", "5|4"), "ch": ("5|4", "5|4", "5|4"), "chs": ("5", "54", "54"),
    "ck": ("5|45", "5|45", "5|45"), "cs": ("4", "4", "4"), "csz": ("4", "4", "4"), "cz": ("4", "4", "4"), "czs": ("4", "4", "4"),
    "d": ("3", "3", "3"), "drs": ("4", "4", "4"), "drz": ("4", "4", "4"), "ds": ("4", "4", "4"), "dsh": ("4", "4", "4"),
    "dsz": ("4", "4", "4"), "dt": ("3", "3", "3"), "dz": ("4", "4", "4"), "dzh": ("4", "4", "4"), "dzs": ("4", "4", "4"),
    "f": ("7", "7", "7"), "fb": ("7", "7", "7"), "g": ("5", "5", "5"), "h": ("5", "5", ""),
    "k": ("5", "5", "5"), "kh": ("5", "5", "5"), "ks": ("5", "54", "54"), "l": ("8", "8", "8"),
    "m": ("6", "6", "6"), "mn": ("66", "66", "66"), "n": ("6", "6", "6"), "nm": ("66", "66", "66"),
    "p": ("7", "7", "7"), "pf": ("7", "7", "7"), "ph": ("7", "7", "7"), "q": ("5", "5", "5"),
    "r": ("9", "9", "9"), "rs": ("94|4", "94|4", "94|4"), "rz": ("94|4", "94|4", "94|4"),
    "s": ("4", "4", "4"), "sc": ("2", "4", "4"), "sch": ("4", "4", "4"), "schd": ("2", "43", "43"), "scht": ("2", "43", "43"),
    "schtch": ("2", "4", "4"), "schtsch": ("2", "4", "4"), "schtsh": ("2", "4", "4"), "sd": ("2", "43", "43"),
    "sh": ("4", "4", "4"), "shch": ("2", "4", "4"), "shd": ("2", "43", "43"), "sht": ("2", "43", "43"),
    "shtch": ("2", "4", "4"), "shtsh": ("2", "4", "4"), "st": ("2", "43", "43"), "stch": ("2", "4", "4"),
    "strs": ("2", "4", "4"), "strz": ("2", "4", "4"), "stsch": ("2", "4", "4"), "stsh": ("2", "4", "4"),
    "sz": ("4", "4", "4"), "szcz": ("2", "4", "4"), "szd": ("2", "43", "43"), "szt": ("2", "43", "43"),
    "t": ("3", "3", "3"), "tc": ("4", "4", "4"), "tch": ("4", "4", "4"), "th": ("3", "3", "3"), "trs": ("4", "4", "4"),
    "trz": ("4", "4", "4"), "ts": ("4", "4", "4"), "tsch": ("4", "4", "4"), "tsh": ("4", "4", "4"), "tsz": ("4", "4", "4"),
    "ttch": ("4", "4", "4"), "tts": ("4", "4", "4"), "ttsch": ("4", "4", "4"), "ttsz": ("4", "4", "4"), "ttz": ("4", "4", "4"),
    "tz": ("4", "4", "4"), "tzs": ("4", "4", "4"), "v": ("7", "7", "7"), "w": ("7", "7", "7"), "x": ("5", "54", "54"),
    "z": ("4", "4", "4"), "zd": ("2", "43", "43"), "zdz": ("2", "4", "4"), "zdzh": ("2", "4", "4"), "zh": ("4", "4", "4"),
    "zhd": ("2", "43", "43"), "zhdzh": ("2", "4", "4"), "zs": ("4", "4", "4"), "zsch": ("4", "4", "4"), "zsh": ("4", "4", "4"),
}  # fmt: skip


LONGEST = max(map(len, RULES))
VOWELS = set("aeiou")
FORCE = {"mn", "nm"}  # both coded, though the codes repeat


def dm_soundex(name: str) -> list[str]:
    """Every Daitch–Mokotoff code of a name: 'Moskowitz' and 'Moskovitz' are 645740."""
    s = _ascii(name)
    branches: list[tuple[str, str | None]] = [("", None)]
    i = 0
    while i < len(s):
        for n in range(min(LONGEST, len(s) - i), 0, -1):
            rule = s[i : i + n]
            if rule in RULES:
                break
        else:
            i += 1
            continue
        start, vowel, other = RULES[rule]
        nxt = s[i + n] if i + n < len(s) else ""
        options = (start if i == 0 else vowel if nxt in VOWELS else other).split("|")
        grown: list[tuple[str, str | None]] = []
        for code, last in branches:
            for rep in options:
                grown.append(
                    (code, rep) if rep == last and rule not in FORCE else (code + rep, rep)
                )
        branches = list(dict.fromkeys(grown))[:32]
        i += n
    return list(dict.fromkeys((c + "000000")[:6] for c, _ in branches))


# --- Given names ---------------------------------------------------------------------

# English name ← Latin nominative forms used in English parish registers. Case endings
# are added below (Johannes, Johannis; Maria, Mariae), so "filius Johannis" reads too.
LATIN = {
    "John": ["Johannes", "Joannes"], "William": ["Gulielmus", "Guilielmus", "Willelmus"],
    "Thomas": ["Thomas"], "Richard": ["Ricardus", "Richardus"], "Robert": ["Robertus"],
    "Henry": ["Henricus"], "James": ["Jacobus"], "Charles": ["Carolus"],
    "George": ["Georgius"], "Edward": ["Edwardus"], "Francis": ["Franciscus"],
    "Peter": ["Petrus"], "Nicholas": ["Nicholaus", "Nicolaus"], "Hugh": ["Hugo"],
    "Ralph": ["Radulphus", "Radulfus"], "Geoffrey": ["Galfridus"],
    "Walter": ["Gualterus", "Walterus"], "Roger": ["Rogerus"], "Lawrence": ["Laurentius"],
    "Matthew": ["Matthaeus", "Mattheus"], "Stephen": ["Stephanus"],
    "Christopher": ["Christopherus", "Christophorus"], "Bartholomew": ["Bartholomaeus"],
    "Giles": ["Aegidius", "Egidius"], "Andrew": ["Andreas"], "Anthony": ["Antonius"],
    "Edmund": ["Edmundus"], "Joseph": ["Josephus"], "Philip": ["Philippus"],
    "Arthur": ["Arthurus"], "Ambrose": ["Ambrosius"], "Humphrey": ["Humfridus", "Humphredus"],
    "Gregory": ["Gregorius"], "Lewis": ["Ludovicus"], "Jeremiah": ["Jeremias"],
    "Zachary": ["Zacharias"], "Isaac": ["Isaacus"], "Mark": ["Marcus"], "Luke": ["Lucas"],
    "Paul": ["Paulus"], "Timothy": ["Timotheus"], "Adam": ["Adamus"], "Michael": ["Michael"],
    "Mary": ["Maria"], "Ann": ["Anna"], "Elizabeth": ["Elizabetha", "Elisabetha"],
    "Joan or Jane": ["Johanna", "Joanna"], "Margaret": ["Margareta", "Margaretta"],
    "Catherine": ["Catharina", "Katherina", "Katharina"], "Sarah": ["Sara"],
    "Susanna": ["Susanna"], "Alice": ["Alicia"], "Agnes": ["Agnes"], "Isabel": ["Isabella"],
    "Bridget": ["Brigitta", "Brigida"], "Gillian or Juliana": ["Juliana"],
    "Denise": ["Dionysia"], "Joyce": ["Jocosa"], "Honor": ["Honora", "Honoria"],
    "Ellen or Helen": ["Helena", "Elena"], "Eleanor": ["Eleanora", "Alienora"],
    "Dorothy": ["Dorothea"], "Frances": ["Francisca"], "Christian": ["Christiana"],
    "Lucy": ["Lucia"], "Cecily": ["Cecilia"], "Prudence": ["Prudentia"], "Grace": ["Gratia"],
    "Esther": ["Hestera", "Esthera"], "Martha": ["Martha"], "Hannah": ["Hanna"],
}  # fmt: skip

# Pet names and the formal names they usually stand for.
PET = {
    "polly": ["Mary"], "molly": ["Mary"], "mamie": ["Mary"], "peggy": ["Margaret"],
    "meg": ["Margaret"], "maggie": ["Margaret"], "madge": ["Margaret"],
    "betty": ["Elizabeth"], "betsy": ["Elizabeth"], "bess": ["Elizabeth"],
    "beth": ["Elizabeth"], "eliza": ["Elizabeth"], "lizzie": ["Elizabeth"],
    "libby": ["Elizabeth"], "elsie": ["Elizabeth", "Alice"], "nancy": ["Ann"],
    "nan": ["Ann"], "annie": ["Ann"], "patty": ["Martha"], "patsy": ["Martha"],
    "mattie": ["Martha", "Matilda"], "sally": ["Sarah"], "sadie": ["Sarah"],
    "kitty": ["Catherine"], "kate": ["Catherine"], "katie": ["Catherine"],
    "jenny": ["Jane", "Janet"], "nell": ["Ellen", "Eleanor", "Helen"],
    "nellie": ["Ellen", "Eleanor", "Helen"], "dolly": ["Dorothy"], "fanny": ["Frances"],
    "sukey": ["Susanna"], "susie": ["Susanna"], "biddy": ["Bridget"], "jack": ["John"],
    "johnny": ["John"], "bill": ["William"], "billy": ["William"], "will": ["William"],
    "dick": ["Richard"], "bob": ["Robert"], "rob": ["Robert"], "hob": ["Robert"],
    "harry": ["Henry"], "hal": ["Henry"], "jim": ["James"], "jem": ["James"],
    "jamie": ["James"], "charlie": ["Charles"], "ned": ["Edward", "Edmund"],
    "ted": ["Edward", "Theodore"], "teddy": ["Edward", "Theodore"], "eddie": ["Edward"],
    "tom": ["Thomas"], "tommy": ["Thomas"], "kit": ["Christopher", "Catherine"],
    "nick": ["Nicholas"], "tony": ["Anthony"], "sam": ["Samuel"], "ben": ["Benjamin"],
    "joe": ["Joseph"], "dan": ["Daniel"], "wat": ["Walter"], "hodge": ["Roger"],
    "larry": ["Lawrence"], "sandy": ["Alexander"], "fred": ["Frederick", "Alfred"],
    "alf": ["Alfred"], "bert": ["Albert", "Herbert", "Robert"], "ernie": ["Ernest"],
    "archie": ["Archibald"],
}  # fmt: skip

# Clerks' abbreviations in registers, censuses and wills.
ABBREVIATIONS = {
    "wm": "William", "willm": "William", "jno": "John", "jn": "John", "thos": "Thomas",
    "jas": "James", "chas": "Charles", "geo": "George", "saml": "Samuel",
    "benj": "Benjamin", "richd": "Richard", "robt": "Robert", "edwd": "Edward",
    "danl": "Daniel", "jos": "Joseph", "josh": "Joshua", "nathl": "Nathaniel",
    "xpher": "Christopher", "xtopher": "Christopher", "eliz": "Elizabeth",
    "elizth": "Elizabeth", "margt": "Margaret", "mgt": "Margaret", "cath": "Catherine",
    "hy": "Henry", "hen": "Henry", "abm": "Abraham", "alexr": "Alexander",
    "fredk": "Frederick", "mary": "Mary",
}  # fmt: skip


def _inflections(latin: str) -> list[str]:
    low = latin.lower()
    if low.endswith("us"):
        stem = low[:-2]
        return [low, stem + "i", stem + "o", stem + "um"]
    if low.endswith("es"):  # Johannes, Johannis
        stem = low[:-2]
        return [low, stem + "is", stem + "i", stem + "em"]
    if low.endswith("a"):
        stem = low[:-1]
        return [low, stem + "ae", stem + "am", stem + "e"]
    return [low]


LATIN_INDEX: dict[str, list[str]] = {}
for _english, _forms in LATIN.items():
    for _form in _forms:
        for _inflected in _inflections(_form):
            LATIN_INDEX.setdefault(_inflected, [])
            if _english not in LATIN_INDEX[_inflected]:
                LATIN_INDEX[_inflected].append(_english)


def given_forms(name: str) -> dict[str, list[str]]:
    """What a first name might stand for, and the other forms to search."""
    key = _ascii(name.split()[0]) if name.split() else ""
    english: list[str] = []
    english += LATIN_INDEX.get(key, [])
    english += PET.get(key, [])
    if key in ABBREVIATIONS:
        english.append(ABBREVIATIONS[key])
    english = list(dict.fromkeys(english))
    # The other way: forms of the English name.
    target = english or [name.strip().title()]
    latin = [f for e in target for f in LATIN.get(e, [])]
    for e, forms in LATIN.items():
        if any(t.lower() in e.lower().split(" or ") for t in target):
            latin += forms
    pets = [p.title() for p, full in PET.items() if any(t in full for t in target)]
    abbr = [a.title() for a, full in ABBREVIATIONS.items() if full in target and a != full.lower()]
    return {
        "stands_for": english,
        "latin": list(dict.fromkeys(latin)),
        "pet_names": pets,
        "abbreviations": abbr,
    }


# --- Surname spellings ----------------------------------------------------------------

_SWAPS = [
    ("ph", "f"), ("f", "ph"), ("ck", "k"), ("ck", "c"), ("c", "k"), ("k", "c"),
    ("y", "i"), ("i", "y"), ("ey", "y"), ("ie", "y"), ("ay", "ey"), ("ou", "ow"),
    ("ow", "ou"), ("th", "t"), ("son", "sen"), ("sen", "son"), ("ll", "l"), ("tt", "t"),
    ("nn", "n"), ("ss", "s"), ("mm", "m"), ("ea", "ee"), ("ee", "ea"),
]  # fmt: skip
_ENDINGS = [("le", "el"), ("el", "le"), ("son", "sone")]


def spellings(surname: str, limit: int = 12) -> list[str]:
    """Spellings a clerk might have written for a surname, by common changes. Only
    suggestions: the real record may have something else entirely."""
    base = _ascii(surname)
    if len(base) < 3:
        return []
    out: list[str] = []

    def add(s: str) -> None:
        if s != base and len(s) >= 3 and s not in out:
            out.append(s)

    vowels = "aeiouy"
    for a, b in _SWAPS:
        i = base.find(a, 1)
        if i > 0 and not (a == "th" and i + 2 == len(base)):
            add(base[:i] + b + base[i + len(a) :])
    for a, b in _ENDINGS:
        if base.endswith(a) and len(base) > len(a) + 1:
            add(base[: -len(a)] + b)
    if base.endswith("e"):
        if not (base[-2] in "lr" and base[-3] not in vowels):  # Browne → Brown, not Sampl
            add(base[:-1])
    elif not base.endswith(("s", "n")):
        add(base + "e")
    add(base[:-1] if base.endswith("s") else base + "s")
    for i in range(1, len(base) - 1):  # one doubled consonant between vowels: Pery → Perry
        if base[i] in "bcdfgklmnprst" and base[i - 1] in vowels and base[i + 1] in vowels:
            add(base[:i] + base[i] + base[i:])
            break
    return [s.title() for s in out[:limit]]


def variants(name: str) -> dict:
    """Everything for one name: first-name forms, surname spellings and codes."""
    parts = re.sub(r"[/()]", " ", name or "").split()
    if not parts:
        return {"name": "", "note": "Give a name."}
    surname = parts[-1] if len(parts) > 1 else parts[0]
    out: dict = {"name": " ".join(parts)}
    if len(parts) > 1:
        out["given"] = given_forms(parts[0])
    else:
        # One word alone may be a first name as written (Gulielmus, Jno, Polly).
        alone = given_forms(parts[0])
        if alone["stands_for"]:
            out["given"] = alone
    out["surname"] = {
        "name": surname,
        "spellings": spellings(surname),
        "soundex": soundex(surname),
        "daitch_mokotoff": dm_soundex(surname),
    }
    out["note"] = (
        "Spellings are suggestions from common changes, not a complete list. Indexes that "
        "search by Soundex group names with the same code; Daitch–Mokotoff is used by "
        "JewishGen and many Central and Eastern European indexes."
    )
    return out
