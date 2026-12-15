"""Making and turning off AI tool connection keys (signed-in, in the app)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.conf import settings
from django.db.models import Q
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema, Status

from core.models import audit
from projects.permissions import editable_projects, visible_projects

from .models import ConnectionKey

router = Router()


def endpoint() -> str:
    return settings.SITE_URL.rstrip("/") + "/api/v1/mcp"


def key_json(k: ConnectionKey, user) -> dict[str, Any]:
    return {
        "id": str(k.id),
        "name": k.name,
        "hint": k.hint,
        "made_by": "You" if k.user_id == user.id else (k.user.display_name or "A project member"),
        "created_at": k.created_at.isoformat(),
        "expires_at": k.expires_at.isoformat(),
        "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
        "active": k.active,
        "revoked": k.revoked_at is not None,
    }


@router.get("/projects/{project_id}/connection-keys")
def list_keys(request: HttpRequest, project_id: UUID) -> dict[str, Any]:
    project = get_object_or_404(visible_projects(request.user), pk=project_id)
    keys = ConnectionKey.objects.filter(project=project).select_related("user")
    if project.owner_id != request.user.id:
        keys = keys.filter(user=request.user)  # the owner sees everyone's keys
    return {
        "endpoint": endpoint(),
        "can_make": editable_projects(request.user).filter(pk=project.pk).exists(),
        "keys": [key_json(k, request.user) for k in keys],
    }


class KeyIn(Schema):
    name: str


@router.post("/projects/{project_id}/connection-keys", response={201: dict})
def make_key(request: HttpRequest, project_id: UUID, payload: KeyIn):
    project = get_object_or_404(editable_projects(request.user), pk=project_id)
    name = " ".join(payload.name.split())[:80] or "My AI tool"
    k, key = ConnectionKey.make(request.user, project, name)
    audit(request.user, "connection_key.made", k, project=str(project.id), name=name)
    return Status(201, {**key_json(k, request.user), "key": key, "endpoint": endpoint()})


@router.delete("/connection-keys/{key_id}", response={204: None})
def turn_off(request: HttpRequest, key_id: UUID):
    k = get_object_or_404(
        ConnectionKey.objects.filter(Q(user=request.user) | Q(project__owner=request.user)),
        pk=key_id,
    )
    if k.revoked_at is None:
        k.revoked_at = timezone.now()
        k.save(update_fields=["revoked_at", "updated_at"])
        audit(request.user, "connection_key.turned_off", k, project=str(k.project_id))
    return Status(204, None)
