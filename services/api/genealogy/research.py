"""The research log (WP16 stage 3, ADR-059): every search, with where, what for, how and
what came of it. "Nothing found" is kept, but only with the method."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal
from uuid import UUID

from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from core.models import audit
from history.models import LivingStatus, Person
from projects.permissions import editable_projects, visible_projects

from .letters import WANTS, about_person, compose, recipients
from .models import ResearchLogEntry, SearchResult

router = Router()


def entry_json(e: ResearchLogEntry) -> dict[str, Any]:
    return {
        "id": str(e.id),
        "person_id": str(e.person_id) if e.person_id else None,
        "where": e.where,
        "source_key": e.source_key,
        "searched_for": e.searched_for,
        "method": e.method,
        "result": e.result,
        "result_label": SearchResult(e.result).label,
        "found": e.found,
        "url": e.url,
        "note": e.note,
        "searched_on": e.searched_on.isoformat(),
        "by_assistant": e.by_assistant,
    }


class EntryIn(Schema):
    person_id: UUID | None = None
    where: str
    searched_for: str
    method: str = ""
    result: Literal["found", "unsure", "nothing"]
    found: int | None = None
    url: str = ""
    note: str = ""
    searched_on: date | None = None


@router.get("/projects/{project_id}/research-log")
def research_log(
    request: HttpRequest, project_id: UUID, person_id: UUID | None = None
) -> list[dict[str, Any]]:
    project = get_object_or_404(visible_projects(request.user), pk=project_id)
    entries = ResearchLogEntry.objects.filter(project=project)
    if person_id:
        entries = entries.filter(person_id=person_id)
    return [entry_json(e) for e in entries[:500]]


def _clean(text: str, limit: int) -> str:
    return " ".join((text or "").split())[:limit]


@router.post("/projects/{project_id}/research-log", response={201: dict})
def add_entry(request: HttpRequest, project_id: UUID, payload: EntryIn):
    project = get_object_or_404(editable_projects(request.user), pk=project_id)
    person = None
    if payload.person_id:
        person = get_object_or_404(Person, pk=payload.person_id, project=project)
    where = _clean(payload.where, 200)
    searched_for = _clean(payload.searched_for, 500)
    method = payload.method.strip()[:2000]
    if not where or not searched_for:
        raise HttpError(422, "Say where you searched and what you looked for.")
    if payload.result == "nothing" and len(method) < 10:
        raise HttpError(
            422,
            "Say how you searched (names and spellings, years, places, which index or "
            "images), so 'nothing found' means something later.",
        )
    url = payload.url.strip()[:500]
    if url and not url.startswith(("https://", "http://")):
        raise HttpError(422, "Links must start with https://.")
    on = payload.searched_on or timezone.localdate()
    if on > timezone.localdate():
        raise HttpError(422, "The date of a search can't be in the future.")
    e = ResearchLogEntry.objects.create(
        project=project, person=person, where=where, searched_for=searched_for,
        method=method, result=payload.result,
        found=payload.found if payload.found and payload.found > 0 else None,
        url=url, note=payload.note.strip()[:2000], searched_on=on, by=request.user,
    )  # fmt: skip
    audit(request.user, "research.log", e, result=e.result)
    return Status(201, entry_json(e))


@router.delete("/projects/{project_id}/research-log/{entry_id}", response={204: None})
def delete_entry(request: HttpRequest, project_id: UUID, entry_id: UUID):
    project = get_object_or_404(editable_projects(request.user), pk=project_id)
    e = get_object_or_404(ResearchLogEntry, pk=entry_id, project=project)
    audit(request.user, "research.unlog", e)
    e.delete()
    return Status(204, None)


def log_assistant_search(
    user, project_id, where: str, key: str, query: str, method: str, count: int, url: str = ""
) -> None:
    """The assistant's own searches go in the chat's project log, "nothing found"
    included, with the exact query as the method."""
    if not project_id or not editable_projects(user).filter(pk=project_id).exists():
        return
    ResearchLogEntry.objects.create(
        project_id=project_id, where=where[:200], source_key=key[:100],
        searched_for=query[:500], method=method[:2000],
        result=SearchResult.FOUND if count else SearchResult.NOTHING,
        found=count or None, url=url[:500], searched_on=timezone.localdate(),
        by=user, by_assistant=True,
    )  # fmt: skip


def _person_who_died(request: HttpRequest, project_id: UUID, person_id: UUID):
    project = get_object_or_404(visible_projects(request.user), pk=project_id)
    person = get_object_or_404(Person, pk=person_id, project=project)
    if person.living_status != LivingStatus.DECEASED:
        raise HttpError(
            422, "This person may be living, so ArchiveHub won't draft a letter about them."
        )
    return project, person


@router.get("/projects/{project_id}/people/{person_id}/letter")
def letter_options(request: HttpRequest, project_id: UUID, person_id: UUID) -> dict[str, Any]:
    """What a letter about this person could ask for, and archives it could go to."""
    project, person = _person_who_died(request, project_id, person_id)
    about = about_person(project, person)
    return {
        "wants": [{"key": k, "label": v[0]} for k, v in WANTS.items()],
        "to": recipients(about.places),
    }


class LetterIn(Schema):
    to: str = ""
    wants: str
    details: str = ""


@router.post("/projects/{project_id}/people/{person_id}/letter")
def draft_letter(
    request: HttpRequest, project_id: UUID, person_id: UUID, payload: LetterIn
) -> dict[str, Any]:
    """A draft for the person to edit and send. Nothing is sent or saved."""
    project, person = _person_who_died(request, project_id, person_id)
    try:
        return compose(
            about_person(project, person), payload.to[:200], payload.wants, payload.details[:2000]
        )
    except ValueError as exc:
        raise HttpError(422, str(exc)) from exc
