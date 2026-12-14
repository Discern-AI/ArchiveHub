"""Live guided interviews (SPEC §4). The original audio and the full transcript are the
evidence; notes and questions picked up by the assistant are interpretation, stored
separately and always linked back to transcript lines."""

import uuid

from django.conf import settings
from django.db import models

from core.models import BaseModel

# Shown before recording starts and stored with the consent record, word for word.
RECORDING_NOTICE = (
    "This interview will be recorded and transcribed. Before you start, tell anyone else "
    "who will be speaking that they're being recorded, and check they're happy to be. "
    "The recording stays private to this chat and its project."
)


def audio_path(instance: "InterviewSession", filename: str) -> str:
    return f"interviews/{instance.chat_id}/{uuid.uuid4().hex}.wav"


class SessionStatus(models.TextChoices):
    READY = "ready", "Ready to record"
    RECORDING = "recording", "Recording"
    PAUSED = "paused", "Paused"
    INTERRUPTED = "interrupted", "Connection lost (recording kept)"
    ENDED = "ended", "Ended"


class InterviewSession(BaseModel):
    chat = models.ForeignKey("projects.Chat", on_delete=models.CASCADE, related_name="interviews")
    started_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    narrator = models.CharField(max_length=120)
    interviewer = models.CharField(max_length=120, blank=True)
    # Consent: who confirmed, when, and the exact notice they saw.
    consent_confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    consent_confirmed_at = models.DateTimeField()
    consent_notice = models.TextField()
    status = models.CharField(
        max_length=12, choices=SessionStatus.choices, default=SessionStatus.READY
    )
    ended_at = models.DateTimeField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(default=0)
    # The original recording: 16 kHz mono 16-bit PCM WAV, never altered after it's saved.
    audio = models.FileField(upload_to=audio_path, blank=True)
    audio_size = models.PositiveBigIntegerField(default=0)
    audio_sha256 = models.CharField(max_length=64, blank=True)
    speech_engine = models.CharField(max_length=100, blank=True)
    analysis_model = models.CharField(max_length=100, blank=True)
    analysis_input_tokens = models.PositiveIntegerField(default=0)
    analysis_output_tokens = models.PositiveIntegerField(default=0)
    # The chat messages written by "End and send".
    transcript_message = models.ForeignKey(
        "projects.Message", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    response_message = models.ForeignKey(
        "projects.Message", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Interview with {self.narrator}"


class Segment(BaseModel):
    """One finished line of transcript, with where it sits in the recording."""

    session = models.ForeignKey(InterviewSession, on_delete=models.CASCADE, related_name="segments")
    line = models.PositiveIntegerField()
    start_ms = models.PositiveIntegerField()
    end_ms = models.PositiveIntegerField()
    text = models.TextField()
    speaker = models.CharField(max_length=120)
    engine = models.CharField(max_length=100)

    class Meta:
        ordering = ["line"]
        constraints = [
            models.UniqueConstraint(fields=["session", "line"], name="unique_segment_line")
        ]


class NoteKind(models.TextChoices):
    PERSON = "person", "Person"
    PLACE = "place", "Place"
    DATE = "date", "Date"
    QUESTION = "question", "Question"


class NoteStatus(models.TextChoices):
    OPEN = "open", "Open"
    ANSWERED = "answered", "Answered"
    DISMISSED = "dismissed", "Dismissed"


class Note(BaseModel):
    """Something the assistant picked up (a person, place or date) or a follow-up question.
    Interpretation only: it points at the transcript lines it came from."""

    session = models.ForeignKey(InterviewSession, on_delete=models.CASCADE, related_name="notes")
    kind = models.CharField(max_length=10, choices=NoteKind.choices)
    text = models.CharField(max_length=300)
    detail = models.CharField(max_length=300, blank=True)
    lines = models.JSONField(default=list)
    status = models.CharField(max_length=10, choices=NoteStatus.choices, default=NoteStatus.OPEN)

    class Meta:
        ordering = ["created_at"]


# --- Stories from relatives (WP16 stage 2, ADR-058) ----------------------------------
# The owner sends a relative a link with a few questions. The relative answers by voice
# or in writing, with no account. Answers wait, outside the archive, until someone who
# can edit the project accepts them (they become archive files) or declines them
# (they're deleted).

STORY_LINK_DAYS = 60
STORY_MAX_QUESTIONS = 5
STORY_MAX_REPLIES = 5


def _story_token() -> str:
    import secrets

    return secrets.token_urlsafe(18)


def story_audio_path(instance: "StoryAnswer", filename: str) -> str:
    # Random storage name, never the sender's filename.
    return f"story-answers/{instance.reply.request.project_id}/{uuid.uuid4().hex}"


class StoryRequest(BaseModel):
    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="story_requests"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Anyone with the link can answer, so it's long and random. It's kept (not hashed)
    # so the owner can copy the link again; closing the link turns it off.
    token = models.CharField(max_length=40, unique=True, default=_story_token)
    relative = models.CharField(max_length=120)  # who it's for, as the owner calls them
    from_name = models.CharField(max_length=120)  # how the owner signs it
    message = models.TextField(blank=True)
    questions = models.JSONField(default=list)
    expires_at = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Questions for {self.relative}"


class ReplyStatus(models.TextChoices):
    WAITING = "waiting", "Waiting for review"
    ACCEPTED = "accepted", "Added to the archive"


class StoryReply(BaseModel):
    """One relative's answers. Untrusted until reviewed; declining deletes it."""

    request = models.ForeignKey(StoryRequest, on_delete=models.CASCADE, related_name="replies")
    answered_by = models.CharField(max_length=120)
    consent_notice = models.TextField()
    consented_at = models.DateTimeField()
    status = models.CharField(
        max_length=10, choices=ReplyStatus.choices, default=ReplyStatus.WAITING
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    files = models.JSONField(default=list)  # archive file ids made on accepting

    class Meta:
        ordering = ["-created_at"]


class StoryAnswer(BaseModel):
    reply = models.ForeignKey(StoryReply, on_delete=models.CASCADE, related_name="answers")
    number = models.PositiveSmallIntegerField()  # 1-based question number
    question = models.TextField()  # copied, so a later edit can't change what was asked
    text = models.TextField(blank=True)
    audio = models.FileField(upload_to=story_audio_path, blank=True)
    audio_type = models.CharField(max_length=40, blank=True)
    audio_size = models.PositiveBigIntegerField(default=0)
    audio_sha256 = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["number"]
        constraints = [
            models.UniqueConstraint(fields=["reply", "number"], name="unique_story_answer")
        ]
