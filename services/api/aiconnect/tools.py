"""What a connected AI tool can do: read one project, never change it (ADR-063).

Every tool is scoped to the key's project. Living people are left out entirely: they aren't
listed, read or named on a line between two people. Nothing here calls another service,
spends credits or writes anything.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from assistant.tools import TOOL_SPECS, ToolKit, _schema
from history.models import LivingStatus, Person

# Reference tools from the assistant that read no user data at all.
SHARED = [
    "read_old_date", "birth_year_from_age", "name_variants", "place_then",
    "explain_term", "explain_record", "search_source_directory",
]  # fmt: skip
LIVING = "a living relative"


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoInput(_In):
    pass


class FindPeopleIn(_In):
    name: str = Field(default="", max_length=200, description="Part of a name; empty for all")


class PersonIn(_In):
    person: str = Field(
        min_length=1, max_length=200, description="A name, or an id from find_people"
    )


class TwoPeopleIn(_In):
    person_a: str = Field(min_length=1, max_length=200)
    person_b: str = Field(min_length=1, max_length=200)


class SearchFilesIn(_In):
    query: str = Field(min_length=1, max_length=200)


class LogIn(_In):
    person: str = Field(default="", max_length=200)


class Reader:
    """The tools for one project, read as one user."""

    def __init__(self, user, project):
        self.user, self.project = user, project

    # People -----------------------------------------------------------------------

    def _dead(self):
        return Person.objects.filter(project=self.project, living_status=LivingStatus.DECEASED)

    def _one(self, text: str) -> Person | dict[str, Any]:
        text = text.strip()
        people = self._dead()
        try:
            found = list(people.filter(pk=UUID(text)))
        except ValueError:  # a name, not an id
            found = []
        if not found:
            found = list(people.filter(name__iexact=text)) or list(
                people.filter(name__icontains=text)[:6]
            )
        if not found:
            return {"error": f"No one who has died called “{text}” in this project. "
                    "Living people are never shared with a connected tool."}  # fmt: skip
        if len(found) > 1:
            return {"error": f"More than one person matches “{text}”.",
                    "matches": [{"id": str(p.id), "name": p.name} for p in found]}  # fmt: skip
        return found[0]

    def _years(self, values: dict, *events: str) -> str:
        for e in events:
            d = values.get(f"{e} date")
            if d is not None:
                return d.value
        return ""

    def about_project(self, args: NoInput) -> dict[str, Any]:
        from archive.models import FileAsset

        everyone = Person.objects.filter(project=self.project)
        hidden = everyone.exclude(living_status=LivingStatus.DECEASED).count()
        return {
            "title": self.project.title,
            "summary": self.project.summary,
            "people_who_died": everyone.count() - hidden,
            "people_hidden": hidden,
            "files": FileAsset.objects.filter(project=self.project).count(),
            "note": "Read-only. People who may be living are never shared with a connected "
            "tool. Facts can be wrong: each has its evidence and how sure it is.",
        }

    def find_people(self, args: FindPeopleIn) -> dict[str, Any]:
        from genealogy.exporter import current_values

        people = self._dead()
        if args.name.strip():
            people = people.filter(name__icontains=args.name.strip())
        people = list(people.order_by("name")[:50])
        values = current_values(self.project, [p.id for p in people])
        return {
            "people": [
                {
                    "id": str(p.id),
                    "name": p.name,
                    "born": self._years(values.get(p.id, {}), "birth", "baptism"),
                    "died": self._years(values.get(p.id, {}), "death", "burial"),
                }
                for p in people
            ],  # fmt: skip
            "note": "Only people who have died. At most 50; narrow it with a name.",
        }

    def get_person(self, args: PersonIn) -> dict[str, Any]:
        from genealogy.evidence import strength
        from genealogy.exporter import current_values
        from genealogy.models import RelationKind, Relationship
        from history.models import Assertion, AssertionEvidence

        p = self._one(args.person)
        if isinstance(p, dict):
            return p
        values = current_values(self.project, [p.id]).get(p.id, {})
        facts = []
        for predicate, claim in sorted(values.items()):
            rivals = list(
                Assertion.objects.filter(project=self.project, subject_id=p.id,
                                         predicate__iexact=predicate).exclude(pk=claim.pk)
            )  # fmt: skip
            s = strength(claim, rivals)
            facts.append({
                "fact": predicate, "value": claim.value, "how_sure": s["level"], "why": s["why"],
                "evidence": AssertionEvidence.objects.filter(assertion=claim).count(),
            })  # fmt: skip
        links = Relationship.objects.filter(project=self.project).filter(
            person=p
        ) | Relationship.objects.filter(project=self.project, relative=p)

        def name(other: Person) -> str:
            return other.name if other.living_status == LivingStatus.DECEASED else LIVING

        family: dict[str, list[str]] = {"parents": [], "partners": [], "children": []}
        for r in links.select_related("person", "relative"):
            if r.kind == RelationKind.PARENT:
                if r.relative_id == p.id:
                    family["parents"].append(name(r.person))
                else:
                    family["children"].append(name(r.relative))
            else:
                family["partners"].append(name(r.relative if r.person_id == p.id else r.person))
        return {"id": str(p.id), "name": p.name, "sex": p.sex, "facts": facts, **family}

    def how_related(self, args: TwoPeopleIn) -> dict[str, Any]:
        from genealogy.kinship import relationship

        a, b = self._one(args.person_a), self._one(args.person_b)
        for x in (a, b):
            if isinstance(x, dict):
                return x
        r = relationship(self.project, a.id, b.id)
        dead = set(self._dead().values_list("id", flat=True))
        names = r.get("people", {})
        return {
            "summary": r["summary"],
            "ways": [
                {
                    "relationship": w["term"],
                    "line": [names.get(str(x), "") if x in dead else LIVING for x in w["path"]],
                }
                for w in r["ways"]
            ],  # fmt: skip
            "note": "Worked out from the tree's parent and partner links; only as sure as those.",
        }

    def search_files(self, args: SearchFilesIn) -> dict[str, Any]:
        from archive.models import Derivative
        from history import queries

        q = queries.terms(args.query)
        out = []
        texts = Derivative.objects.filter(kind="text", file__project=self.project)
        for d in texts.select_related("file"):
            low = d.text.lower()
            hits = [t for t in q if t in low]
            if not hits or len(hits) < queries.min_score(q):
                continue
            at = low.find(hits[0])
            out.append({
                "file": d.file.name, "file_id": str(d.file_id), "how_read": d.method,
                "note": d.note or None, "passage": d.text[max(0, at - 300) : at + 500].strip(),
            })  # fmt: skip
            if len(out) >= 8:
                break
        return {
            "results": out,
            "note": "Text read from the project's files. Machine and AI readings can be wrong; "
            "[unread] marks a word nobody could read, and “word [?]” is a guess.",
        }

    def research_log(self, args: LogIn) -> dict[str, Any]:
        from genealogy.models import ResearchLogEntry

        entries = ResearchLogEntry.objects.filter(project=self.project).filter(
            person__living_status=LivingStatus.DECEASED
        ) | ResearchLogEntry.objects.filter(project=self.project, person__isnull=True)
        if args.person.strip():
            entries = entries.filter(person__name__icontains=args.person.strip())
        return {
            "entries": [
                {
                    "on": e.searched_on.isoformat(),
                    "where": e.where,
                    "looked_for": e.searched_for,
                    "how": e.method or None,
                    "result": e.get_result_display(),
                    "url": e.url or None,
                }
                for e in entries.order_by("-searched_on")[:50]
            ],  # fmt: skip
            "note": "Searches already made, including those that found nothing.",
        }

    def tree_checks(self, args: NoInput) -> dict[str, Any]:
        from genealogy.health import check_tree

        dead = {str(i) for i in self._dead().values_list("id", flat=True)}
        result = check_tree(self.project)
        findings = []
        for f in result["findings"]:
            people = [p["name"] for p in f["people"] if p["id"] in dead]
            if f["people"] and not people:
                continue  # only about living people
            files = [x["name"] for x in f.get("files", [])]
            findings.append({"kind": f["kind"], "title": f["title"], "detail": f["detail"],
                             "people": people, "files": files})  # fmt: skip
        return {"findings": findings, "note": result.get("note", "")}


OWN = [
    ("about_project", "What this project is, and how many people and files it has.", NoInput),
    ("find_people", "People in the family tree who have died, with birth and death dates. "
     "People who may be living are never shared.", FindPeopleIn),
    ("get_person", "One person who has died: each fact in use, how sure it is and why, and "
     "their parents, partners and children.", PersonIn),
    ("how_related", "How two people in the tree are related, with the line between them.",
     TwoPeopleIn),
    ("search_files", "Search the text read from the project's own files (letters, "
     "certificates, transcriptions).", SearchFilesIn),
    ("research_log", "The searches already made, including those that found nothing.", LogIn),
    ("tree_checks", "Things in the tree worth a second look: impossible dates, possible "
     "duplicates, dates with no source.", NoInput),
]  # fmt: skip


def definitions() -> list[dict[str, Any]]:
    shared = [(n, d, m) for n, d, m in TOOL_SPECS if n in SHARED]
    return [
        {"name": n, "description": d, "inputSchema": _schema(m),
         "annotations": {"readOnlyHint": True, "openWorldHint": False}}
        for n, d, m in [*OWN, *shared]
    ]  # fmt: skip


def call(user, project, name: str, arguments: Any) -> tuple[str, bool]:
    """Run a tool; returns (JSON text, is_error)."""
    own = {n: m for n, _, m in OWN}
    if name in own:
        try:
            args = own[name].model_validate(arguments or {})
        except ValidationError as exc:
            return json.dumps(
                {"error": "INVALID_INPUT", "detail": exc.errors()[:3]}, default=str
            ), True
        result = getattr(Reader(user, project), name)(args)
        return json.dumps(result, ensure_ascii=False, default=str), "error" in result
    if name in SHARED:
        return ToolKit(user=user).run(name, arguments or {})
    return json.dumps({"error": f"Unknown tool {name}"}), True
