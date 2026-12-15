"""Evidence rules (WP16 stage 3, ADR-059).

- Copies of one original (an index entry, a transcript and an image of the same register
  entry) count once: they share a copy group.
- A claim's strength is worked out from its evidence: no source, a single source,
  corroborated (two or more independent sources agree) or contradicted (a source
  disputes it, or another answer to the same question has a source).
- A record is linked to a person only when at least two facts besides the name agree,
  and the person linking it says which.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

# The facts that can agree between a record and a person, besides their name.
MATCH_FACTS = [
    "birth year or age",
    "birthplace",
    "place they lived",
    "father's name",
    "mother's name",
    "spouse's name",
    "child's name",
    "occupation",
    "date or place of death",
    "date or place of marriage",
]
NEEDED = 2

STRENGTH_TEXT = {
    "none": "No source yet",
    "single": "One source",
    "corroborated": "Corroborated",
    "contradicted": "Contradicted",
}


def independent(evidence: Iterable[Any]) -> int:
    """How many independent sources: copies of one original count once."""
    groups: set[Any] = set()
    for e in evidence:
        groups.add(("group", e.copy_group) if e.copy_group else ("own", e.pk))
    return len(groups)


def from_tree_file(e: Any) -> bool:
    """Evidence that is only the imported family tree file. A compiled tree says what
    someone concluded, not where it came from, so it isn't counted as a source."""
    return bool(e.file_id) and e.file.kind == "gedcom"


def strength(claim: Any, rivals: Iterable[Any] = ()) -> dict[str, Any]:
    """`rivals` are the other answers to the same question (different values)."""
    evidence = [e for e in claim.evidence.all() if not from_tree_file(e)]
    tree_only = not evidence and any(True for _ in claim.evidence.all())
    supporting = [e for e in evidence if e.stance == "supports"]
    disputing = [e for e in evidence if e.stance == "disputes"]
    n = independent(supporting)
    rival_backed = [
        r
        for r in rivals
        if any(e.stance == "supports" and not from_tree_file(e) for e in r.evidence.all())
    ]
    if disputing or rival_backed:
        level = "contradicted"
    elif n >= 2:
        level = "corroborated"
    elif n == 1:
        level = "single"
    else:
        level = "none"
    if level == "contradicted":
        why = (
            f"{independent(disputing)} source{'s' if independent(disputing) != 1 else ''} disagree"
            if disputing
            else "Another answer to this question has a source"
        )
        if n:
            why += f"; {n} independent source{'s' if n != 1 else ''} back this one"
    elif level == "corroborated":
        why = f"{n} independent sources agree"
    elif level == "single":
        copies = len(supporting) - 1
        why = f"One source ({copies + 1} copies of the same original)" if copies else "One source"
    elif tree_only:
        why = "Only in the imported family tree, which doesn't say where it came from"
    else:
        why = "Nothing backs this yet"
    return {
        "level": level,
        "label": STRENGTH_TEXT[level],
        "why": why,
        "independent": n,
        "disputing": independent(disputing),
    }


def check_agreeing(agreeing: Iterable[str]) -> list[str]:
    """The named facts, cleaned; raises ValueError if fewer than two."""
    chosen = [f for f in MATCH_FACTS if f in set(agreeing)]
    if len(chosen) < NEEDED:
        raise ValueError(
            "Link a record to someone only when at least two facts besides the name agree "
            "(for example the age and the place). Say which agree, or save it as a "
            "'mentions' note instead."
        )
    return chosen


# --- Suggesting which facts agree ---------------------------------------------------

_YEAR = re.compile(r"\b(1[0-9]{3}|20[0-9]{2})\b")
_AGE = re.compile(r"\b(?:aged?|age:?)\s*(\d{1,3})\b", re.I)


def _year(text: str) -> int | None:
    m = _YEAR.search(text or "")
    return int(m.group(1)) if m else None


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-zà-ÿ']+", (text or "").lower()) if len(w) > 2}


def _first_part(place: str) -> str:
    return (place or "").split(",")[0].strip().lower()


def _name_in(name: str, words: set[str]) -> bool:
    parts = [p for p in re.findall(r"[a-zà-ÿ']+", (name or "").lower()) if len(p) > 2]
    return len(parts) >= 2 and all(p in words for p in parts[:1] + parts[-1:])


def suggest(facts: dict[str, str], relatives: dict[str, list[str]], text: str) -> list[str]:
    """Facts that look as if they agree, from the record's own words. Only a
    suggestion: the person linking the record confirms each.

    `facts`: the person's current values by question ("birth date", "birth place",
    "occupation", "death date", "death place", "marriage date", "marriage place").
    `relatives`: names by role ("father", "mother", "spouse", "child").
    """
    low = (text or "").lower()
    words = _words(text)
    out: list[str] = []
    born = _year(facts.get("birth date", ""))
    if born:
        years = [int(y) for y in _YEAR.findall(text or "")]
        ages = [(int(a), y) for a in _AGE.findall(text or "") for y in years]
        if any(abs(y - born) <= 2 for y in years) or any(abs((y - a) - born) <= 2 for a, y in ages):
            out.append("birth year or age")
    if (p := _first_part(facts.get("birth place", ""))) and p in low:
        out.append("birthplace")
    for role, fact in (
        ("father", "father's name"),
        ("mother", "mother's name"),
        ("spouse", "spouse's name"),
        ("child", "child's name"),
    ):
        if any(_name_in(n, words) for n in relatives.get(role, [])):
            out.append(fact)
    if (occ := (facts.get("occupation") or "").strip().lower()) and occ in low:
        out.append("occupation")
    died = _year(facts.get("death date", ""))
    if (died and str(died) in low) or (
        (p := _first_part(facts.get("death place", ""))) and p in low
    ):
        out.append("date or place of death")
    married = _year(facts.get("marriage date", ""))
    if (married and str(married) in low) or (
        (p := _first_part(facts.get("marriage place", ""))) and p in low
    ):
        out.append("date or place of marriage")
    return out
