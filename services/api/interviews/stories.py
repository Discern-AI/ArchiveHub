"""Stories from relatives (WP16 stage 2, ADR-058).

Someone who can edit a project writes up to five questions and gets a link to send a
relative themselves (nothing is sent from here). The relative opens the link, with no
account, and records or types answers. What they send is untrusted and waits outside
the archive until an editor accepts it (it becomes archive files, unchanged) or
declines it (it's deleted)."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.core.files.base import ContentFile
from django.db import transaction
from django.http import FileResponse, HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from archive.models import FileAsset, FileKind, Folder
from archive.processing import after_upload
from core.models import audit
from projects.permissions import editable_projects

from .models import (
    STORY_LINK_DAYS,
    STORY_MAX_QUESTIONS,
    STORY_MAX_REPLIES,
    ReplyStatus,
    StoryAnswer,
    StoryReply,
    StoryRequest,
)

router = Router()

FOLDER = "Stories from relatives"
MAX_AUDIO_MB = 15
MAX_MINUTES = 10  # per answer; the page stops recording here
MAX_TEXT = 20_000  # characters per typed answer

SUGGESTED_QUESTIONS = [
    "What's your earliest memory?",
    "Where did you grow up, and what was the house like?",
    "What do you remember about your grandparents?",
    "How did your parents meet?",
    "What was your first job, and how did you come to do it?",
    "Is there a family story you were told as a child?",
    "What was a typical Sunday like when you were young?",
    "Are there photographs, letters or papers in the family? Who has them?",
]

# Recorded in the browser: WebM or Ogg (Chrome, Firefox), MP4 (Safari); WAV and MP3 too.
AUDIO_TYPES = (
    (lambda h: h[:4] == b"\x1a\x45\xdf\xa3", "audio/webm", "webm"),
    (lambda h: h[:4] == b"OggS", "audio/ogg", "ogg"),
    (lambda h: h[4:8] == b"ftyp", "audio/mp4", "m4a"),
    (lambda h: h[:4] == b"RIFF" and h[8:12] == b"WAVE", "audio/wav", "wav"),
    (lambda h: h[:3] == b"ID3" or h[:2] in (b"\xff\xfb", b"\xff\xf3"), "audio/mpeg", "mp3"),
)
EXTENSIONS = {mime: ext for _, mime, ext in AUDIO_TYPES}


def consent_notice(from_name: str) -> str:
    return (
        f"Your answers go to {from_name}. They'll listen to or read them before keeping "
        "any in their private family archive on ArchiveHub; anything they don't keep is "
        "deleted. Only answer for yourself, and don't record anyone who hasn't agreed."
    )


def _clean(text: str, limit: int) -> str:
    return " ".join((text or "").split())[:limit]


def _state(r: StoryRequest, now=None) -> str:
    now = now or timezone.now()
    if r.closed_at:
        return "closed"
    if r.expires_at <= now:
        return "expired"
    if r.replies.count() >= STORY_MAX_REPLIES:
        return "full"
    return "open"


# --- For the relative: no account -----------------------------------------------------

CLOSED_TEXT = {
    "closed": "This link has been turned off. If you'd still like to answer, ask the person "
    "who sent it for a new one.",
    "expired": "This link has expired. If you'd still like to answer, ask the person who "
    "sent it for a new one.",
    "full": "This link has already been used as many times as it can be. Ask the person "
    "who sent it for a new one.",
}


def _open_request(token: str) -> StoryRequest:
    r = StoryRequest.objects.filter(token=token).first()
    if r is None:
        raise HttpError(404, "This link doesn't work. Check it was copied in full.")
    return r


@router.get("/tell/{token}", auth=None)
def view_questions(request: HttpRequest, token: str) -> dict[str, Any]:
    r = _open_request(token)
    state = _state(r)
    data: dict[str, Any] = {"state": state, "from_name": r.from_name}
    if state != "open":
        data["reason"] = CLOSED_TEXT[state]
        return data
    data.update(
        relative=r.relative,
        message=r.message,
        questions=r.questions,
        consent_notice=consent_notice(r.from_name),
        max_audio_mb=MAX_AUDIO_MB,
        max_minutes=MAX_MINUTES,
    )  # fmt: skip
    return data


def _audio_type(head: bytes) -> str | None:
    return next((mime for test, mime, _ in AUDIO_TYPES if test(head)), None)


@router.post("/tell/{token}", auth=None, response={201: dict})
def send_answers(request: HttpRequest, token: str):
    """Multipart: name, consent, and text_N / audio_N for each question number N."""
    name = _clean(request.POST.get("name", ""), 120)
    if not name:
        raise HttpError(422, "Add your name, so they know who answered.")
    if request.POST.get("consent") != "true":
        raise HttpError(422, "Tick the box to say you're happy to send your answers.")
    limit = MAX_AUDIO_MB * 1024 * 1024
    with transaction.atomic():
        r = get_object_or_404(StoryRequest.objects.select_for_update(), token=token)
        state = _state(r)
        if state != "open":
            raise HttpError(410, CLOSED_TEXT[state])
        answers: list[StoryAnswer] = []
        for n, question in enumerate(r.questions, 1):
            text = (request.POST.get(f"text_{n}") or "").strip()[:MAX_TEXT]
            upload = request.FILES.get(f"audio_{n}")
            answer = StoryAnswer(number=n, question=question, text=text)
            if upload is not None:
                if upload.size == 0 or upload.size > limit:
                    raise HttpError(
                        422, f"Recordings can be up to {MAX_AUDIO_MB} MB each. Try a shorter one."
                    )
                head = upload.read(16)
                upload.seek(0)
                mime = _audio_type(head)
                if mime is None:
                    raise HttpError(422, f"The recording for question {n} couldn't be read.")
                data = upload.read()
                answer.audio_type, answer.audio_size = mime, len(data)
                answer.audio_sha256 = hashlib.sha256(data).hexdigest()
                answer._audio_bytes = data  # type: ignore[attr-defined]
            if answer.text or upload is not None:
                answers.append(answer)
        if not answers:
            raise HttpError(422, "Answer at least one question before sending.")
        reply = StoryReply.objects.create(
            request=r, answered_by=name, consent_notice=consent_notice(r.from_name),
            consented_at=timezone.now(),
        )  # fmt: skip
        for a in answers:
            a.reply = reply
            data = getattr(a, "_audio_bytes", None)
            if data is not None:
                a.audio.save("answer", ContentFile(data), save=False)
            a.save()
    audit(None, "story.reply", reply, answers=len(answers))
    return Status(201, {"thanks": f"Thank you. Your answers have gone to {r.from_name}."})


# --- For the project's editors ----------------------------------------------------------


class RequestIn(Schema):
    relative: str
    from_name: str
    message: str = ""
    questions: list[str]


def _editable_requests(user):
    return StoryRequest.objects.filter(project__in=editable_projects(user))


def _reply_json(reply: StoryReply) -> dict[str, Any]:
    return {
        "id": str(reply.id),
        "answered_by": reply.answered_by,
        "status": reply.status,
        "created_at": reply.created_at.isoformat(),
        "files": reply.files,
        "answers": [
            {
                "id": str(a.id),
                "number": a.number,
                "question": a.question,
                "text": a.text,
                "has_audio": bool(a.audio),
                "audio_type": a.audio_type,
                "audio_size": a.audio_size,
            }  # fmt: skip
            for a in reply.answers.all()
        ],
    }


def _request_json(r: StoryRequest) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "relative": r.relative,
        "from_name": r.from_name,
        "message": r.message,
        "questions": r.questions,
        "path": f"/tell/{r.token}",
        "state": _state(r),
        "expires_at": r.expires_at.isoformat(),
        "created_at": r.created_at.isoformat(),
        "replies": [_reply_json(x) for x in r.replies.prefetch_related("answers")],
    }


@router.get("/story-questions")
def suggested_questions(request: HttpRequest) -> dict[str, Any]:
    return {"questions": SUGGESTED_QUESTIONS, "max": STORY_MAX_QUESTIONS}


@router.get("/projects/{project_id}/story-requests")
def list_requests(request: HttpRequest, project_id: UUID) -> list[dict[str, Any]]:
    project = get_object_or_404(editable_projects(request.user), pk=project_id)
    return [_request_json(r) for r in project.story_requests.all()]


@router.post("/projects/{project_id}/story-requests", response={201: dict})
def create_request(request: HttpRequest, project_id: UUID, payload: RequestIn):
    project = get_object_or_404(editable_projects(request.user), pk=project_id)
    relative = _clean(payload.relative, 120)
    from_name = _clean(payload.from_name, 120)
    questions = [q for q in (_clean(x, 300) for x in payload.questions) if q]
    if not relative:
        raise HttpError(422, "Say who the questions are for.")
    if not from_name:
        raise HttpError(422, "Say who they're from, so your relative knows.")
    if not questions:
        raise HttpError(422, "Add at least one question.")
    if len(questions) > STORY_MAX_QUESTIONS:
        raise HttpError(422, f"Ask up to {STORY_MAX_QUESTIONS} questions at a time.")
    r = StoryRequest.objects.create(
        project=project, created_by=request.user, relative=relative, from_name=from_name,
        message=payload.message.strip()[:1000], questions=questions,
        expires_at=timezone.now() + timedelta(days=STORY_LINK_DAYS),
    )  # fmt: skip
    audit(request.user, "story.request", r, questions=len(questions))
    return Status(201, _request_json(r))


@router.post("/story-requests/{request_id}/close")
def close_request(request: HttpRequest, request_id: UUID) -> dict[str, Any]:
    r = get_object_or_404(_editable_requests(request.user), pk=request_id)
    if r.closed_at is None:
        r.closed_at = timezone.now()
        r.save(update_fields=["closed_at", "updated_at"])
        audit(request.user, "story.close", r)
    return _request_json(r)


@router.get("/story-answers/{answer_id}/audio", response=None)
def answer_audio(request: HttpRequest, answer_id: UUID) -> FileResponse:
    a = get_object_or_404(
        StoryAnswer, pk=answer_id, reply__request__in=_editable_requests(request.user)
    )
    if not a.audio:
        raise HttpError(404, "This answer has no recording.")
    # Inline so it can be played before deciding; the type comes from the bytes.
    response = FileResponse(a.audio.open("rb"), content_type=a.audio_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Cache-Control"] = "private, no-store"
    return response


def _reply_for(user, reply_id: UUID) -> StoryReply:
    return get_object_or_404(
        StoryReply.objects.select_for_update().select_related("request"),
        pk=reply_id, request__in=_editable_requests(user),
    )  # fmt: skip


def _answers_text(reply: StoryReply, answers: list[StoryAnswer]) -> str:
    r = reply.request
    lines = [
        f"Answers from {reply.answered_by}",
        f"Questions from {r.from_name}, sent on {r.created_at:%d %B %Y}. Answered on "
        f"{reply.created_at:%d %B %Y} through an ArchiveHub link.",
        "These are the answers as they were typed; nothing has been changed.",
    ]
    for a in answers:
        if a.text:
            body = a.text
        elif a.audio:
            body = "(Answered in a recording, kept beside this file.)"
        else:
            body = "(Not answered.)"
        lines += ["", f"{a.number}. {a.question}", body]
    return "\n".join(lines) + "\n"


@router.post("/story-replies/{reply_id}/accept")
def accept_reply(request: HttpRequest, reply_id: UUID) -> dict[str, Any]:
    """Add the answers to the project's archive: a text file of the questions and typed
    answers, and each recording unchanged. Safe to repeat."""
    with transaction.atomic():
        reply = _reply_for(request.user, reply_id)
        if reply.status == ReplyStatus.ACCEPTED:
            return _reply_json(reply)
        project = reply.request.project
        folder, _ = Folder.objects.get_or_create(project=project, name=FOLDER)
        answers = list(reply.answers.all())
        day = reply.created_at.date().isoformat()
        made: list[FileAsset] = []
        meta = {"story_reply": str(reply.id), "answered_by": reply.answered_by}
        text = _answers_text(reply, answers).encode("utf-8")
        made.append(
            _store(project, folder, f"Answers from {reply.answered_by} ({day}).txt",
                   text, FileKind.TEXT, "text/plain; charset=utf-8", request.user, meta)
        )  # fmt: skip
        for a in answers:
            if not a.audio:
                continue
            with a.audio.open("rb") as fh:
                data = fh.read()
            name = f"{reply.answered_by}, question {a.number} ({day}).{EXTENSIONS[a.audio_type]}"
            made.append(
                _store(project, folder, name, data, FileKind.AUDIO, a.audio_type, request.user,
                       {**meta, "question": a.question, "number": a.number})
            )  # fmt: skip
        reply.status = ReplyStatus.ACCEPTED
        reply.reviewed_by, reply.reviewed_at = request.user, timezone.now()
        reply.files = [str(f.id) for f in made]
        reply.save()
        audit(request.user, "story.accept", reply, files=len(made))
    # The archive now holds each recording unchanged (same SHA-256), so the waiting
    # copies go: one copy, deleted with the archive file if the owner deletes it.
    for a in answers:
        if a.audio:
            a.audio.delete(save=False)
            a.save(update_fields=["audio", "updated_at"])
    for f in made:
        after_upload(f, request.user)
    return _reply_json(reply)


def _store(project, folder, name, data, kind, content_type, user, meta) -> FileAsset:
    asset = FileAsset(
        project=project, folder=folder, name=name[:255], size=len(data),
        sha256=hashlib.sha256(data).hexdigest(), kind=kind, content_type=content_type,
        uploaded_by=user, metadata=meta,
    )  # fmt: skip
    asset.original.save(name, ContentFile(data), save=False)
    asset.save()
    return asset


@router.delete("/story-replies/{reply_id}", response={204: None})
def decline_reply(request: HttpRequest, reply_id: UUID):
    """Decline: the answers and recordings are deleted. Answers already added to the
    archive stay there (delete those files in the archive)."""
    with transaction.atomic():
        reply = _reply_for(request.user, reply_id)
        if reply.status == ReplyStatus.ACCEPTED:
            raise HttpError(409, "These answers are already in the archive.")
        for a in reply.answers.all():
            if a.audio:
                a.audio.delete(save=False)
        audit(request.user, "story.decline", reply.request, answered_by_given=True)
        reply.delete()
    return Status(204, None)
