"""Old dates and names (WP16 stage 4, ADR-060). Worked out here; nothing is sent
anywhere."""

from __future__ import annotations

from datetime import date
from typing import Any

from django.http import HttpRequest
from ninja import Router
from ninja.errors import HttpError

from .names import variants
from .olddates import birth_from_age, read_date

router = Router()


@router.get("/old-dates")
def old_date(request: HttpRequest, text: str, place: str = "") -> dict[str, Any]:
    if not text.strip():
        raise HttpError(422, "Give a date as it's written in the record.")
    return read_date(text[:300], place[:300])


@router.get("/born-from-age")
def born_from_age(
    request: HttpRequest,
    age: int,
    on: date | None = None,
    year: int | None = None,
    record: str = "",
) -> dict[str, Any]:
    try:
        return birth_from_age(age, on=on, year=year, record=record[:100])
    except ValueError as exc:
        raise HttpError(422, str(exc)) from exc


@router.get("/name-variants")
def name_variants(request: HttpRequest, name: str) -> dict[str, Any]:
    if not name.strip():
        raise HttpError(422, "Give a name.")
    return variants(name[:200])
