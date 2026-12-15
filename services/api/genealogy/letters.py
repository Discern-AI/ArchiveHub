"""Draft letters to archives (WP16 stage 6, ADR-062).

ArchiveHub only drafts: the person reads, edits and sends the letter themselves. Nothing is
sent or stored. The draft says who the letter is about, what's already known and what was
already searched (from the research log), so the archive doesn't repeat it, and asks about
fees before any paid search. Living people are never written about.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from history.countries import countries_in, name_of

# What the letter asks for: (label, what to ask them for).
WANTS: dict[str, tuple[str, str]] = {
    "baptism": ("A baptism", "a baptism record"),
    "marriage": ("A marriage", "a marriage record"),
    "burial": ("A burial", "a burial record"),
    "will": ("A will or probate record", "a will or probate record"),
    "parish": ("Parish registers in general", "any parish register entries"),
    "poor-law": ("Workhouse or poor law records", "any workhouse or poor law records"),
    "school": ("School records", "any school admission or attendance records"),
    "work": ("Work or apprenticeship records", "any employment or apprenticeship records"),
    "military": ("Military records", "any military service records"),
    "photo": ("Photographs or papers", "any photographs, letters or papers"),
    "general": ("Anything about them", "any records that mention them"),
}
ENGLISH = {"GB", "IE", "US", "CA", "AU", "NZ", "IM", "JE", "GG", "ZA"}
RESULT = {"found": "found something", "unsure": "found a possible match", "nothing": "nothing"}


@dataclass
class About:
    name: str
    born: str = ""
    died: str = ""
    places: list[str] = field(default_factory=list)
    searched: list[dict[str, str]] = field(default_factory=list)


def compose(about: About, to: str, wants: str, details: str = "") -> dict[str, Any]:
    if wants not in WANTS:
        raise ValueError("Choose what you're asking for.")
    to = to.strip()
    label, asking = WANTS[wants]
    life = " – ".join(x for x in (about.born, about.died) if x)
    subject = f"Enquiry: {label.lower()} for {about.name}" + (f" ({life})" if life else "")

    lines = [f"Dear {to} team," if to else "Dear Sir or Madam,", ""]
    lines.append(
        f"I am researching my family history and would be grateful for your help in finding "
        f"{asking} for the person below."
    )
    lines += ["", f"Name: {about.name}"]
    if about.born:
        lines.append(f"Born or baptised: {about.born}")
    if about.died:
        lines.append(f"Died or buried: {about.died}")
    if about.places:
        lines.append(f"Places: {'; '.join(about.places)}")
    if details.strip():
        lines += ["", details.strip()]
    if about.searched:
        lines += ["", "I have already searched:"]
        for s in about.searched:
            when = f" ({s['on']})" if s.get("on") else ""
            lines.append(
                f"- {s['where']}{when}: {s['what']} – {RESULT.get(s['result'], s['result'])}"
            )
    lines += [
        "",
        f"Could you tell me whether you hold {asking.replace('any ', '')} for them, and if "
        "so how I could see it or order a copy? If there is a fee for searching or copying, "
        "please let me know before starting. If you don't hold it, I would be grateful to "
        "know who might.",
        "",
        "Thank you for your help.",
        "",
        "Yours sincerely,",
        "",
        "[Your name]",
        "[Your email or postal address]",
    ]

    checks = [
        "Fill in your name and how they can reply.",
        "Check the dates and places: they come from your tree.",
        "Look on the archive's website for its enquiry form or email address, and its fees.",
    ]
    codes = {c for p in about.places for c in countries_in(p)}
    other = sorted(codes - ENGLISH)
    if other:
        langs = ", ".join(name_of(c) for c in other)
        checks.append(
            f"Archives in {langs} may answer faster in their own language. Keep the names, "
            "dates and places exactly as they are if you translate it."
        )
    return {
        "to": to or "the archive",
        "subject": subject,
        "body": "\n".join(lines),
        "checks": checks,
        "note": "A draft for you to edit and send yourself. ArchiveHub hasn't sent or saved it.",
    }


def about_person(project, person) -> About:
    """What the letter says about a person who has died: from the facts in use and the log."""
    from .exporter import current_values
    from .models import ResearchLogEntry

    v = current_values(project, [person.id]).get(person.id, {})

    def event(*names: str) -> str:
        for n in names:
            d, p = v.get(f"{n} date"), v.get(f"{n} place")
            if d or p:
                return ", ".join(x for x in (d.value if d else "", p.value if p else "") if x)
        return ""

    places = []
    for n in ("birth", "baptism", "residence", "death", "burial"):
        p = v.get(f"{n} place")
        if p and p.value not in places:
            places.append(p.value)
    log = ResearchLogEntry.objects.filter(project=project, person=person).order_by("-searched_on")
    return About(
        name=person.name,
        born=event("birth", "baptism"),
        died=event("death", "burial"),
        places=places,
        searched=[
            {
                "where": e.where,
                "what": e.searched_for,
                "result": e.result,
                "on": e.searched_on.strftime("%B %Y"),
            }
            for e in log[:6]
        ],  # fmt: skip
    )


def recipients(places: list[str]) -> list[dict[str, str]]:
    """Archives the letter could go to: the record office for each place, then archives and
    libraries in the directory for the places' countries."""
    from history.models import Source

    from .record_guide import FIND_IT, record_office_for

    out: list[dict[str, str]] = []
    for p in places:
        office = record_office_for(p)
        if "for the parish" in office:
            continue
        name = office.replace(FIND_IT, "").strip()
        if all(r["name"] != name for r in out):
            out.append({"name": name, "why": f"Record office for {p}", "url": ""})
    codes = {c for p in places for c in countries_in(p)}
    if codes:
        for s in Source.objects.filter(kind__in=["archive", "library"]).order_by("name"):
            if codes & set(s.countries or []) and len(out) < 8:
                out.append({"name": s.name, "why": s.coverage_area or "", "url": s.url})
    return out
