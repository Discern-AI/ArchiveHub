"""Stories from relatives (WP16 stage 2, ADR-058). All names are made up."""

import hashlib
import os
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from archive.models import FileAsset, FileKind
from core.models import AuditLog
from interviews.models import StoryAnswer, StoryReply, StoryRequest
from projects.models import Project, ProjectMember, Role

pytestmark = pytest.mark.django_db

WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 60  # the start of a WebM file, as Chrome records
OGG = b"OggS" + b"\x00" * 60


@pytest.fixture
def project(alice):
    return Project.objects.create(owner=alice, title="Example family (synthetic)")


def ask(client, project, **overrides):
    body = {
        "relative": "Aunt Example",
        "from_name": "Sam",
        "message": "I'm putting together the family history.",
        "questions": ["Where did you grow up?", "How did your parents meet?"],
    } | overrides
    return client.post(
        f"/api/v1/projects/{project.id}/story-requests", body, content_type="application/json"
    )


def send(token, name="May Example", consent="true", **fields):
    data = {"name": name, "consent": consent, **fields}
    return Client().post(f"/api/v1/tell/{token}", data)


def token_of(created) -> str:
    return created.json()["path"].rsplit("/", 1)[-1]


def test_owner_makes_a_link_with_up_to_five_questions(alice_client, project):
    r = ask(alice_client, project)
    assert r.status_code == 201
    body = r.json()
    assert body["state"] == "open" and body["path"].startswith("/tell/")
    assert len(token_of(r)) >= 24
    assert ask(alice_client, project, questions=["q"] * 6).status_code == 422
    assert ask(alice_client, project, questions=["  "]).status_code == 422
    assert ask(alice_client, project, relative="").status_code == 422
    assert alice_client.get("/api/v1/story-questions").json()["max"] == 5


def test_only_editors_can_make_or_see_links(alice_client, bob, bob_client, project):
    token = token_of(ask(alice_client, project))
    assert ask(bob_client, project).status_code == 404
    assert bob_client.get(f"/api/v1/projects/{project.id}/story-requests").status_code == 404
    ProjectMember.objects.create(project=project, user=bob, role=Role.VIEWER)
    assert ask(bob_client, project).status_code == 404
    send(token, text_1="By the canal.")
    reply = StoryReply.objects.get()
    assert bob_client.post(f"/api/v1/story-replies/{reply.id}/accept").status_code == 404
    assert bob_client.delete(f"/api/v1/story-replies/{reply.id}").status_code == 404


def test_relative_sees_questions_without_an_account(alice_client, project):
    token = token_of(ask(alice_client, project))
    r = Client().get(f"/api/v1/tell/{token}")
    assert r.status_code == 200
    body = r.json()
    assert body["state"] == "open" and body["from_name"] == "Sam"
    assert body["questions"] == ["Where did you grow up?", "How did your parents meet?"]
    assert "private family archive" in body["consent_notice"]
    assert "project" not in str(body).lower()  # nothing about the project leaks
    assert Client().get("/api/v1/tell/not-a-real-link").status_code == 404


def test_relative_sends_typed_and_recorded_answers(alice_client, project):
    token = token_of(ask(alice_client, project))
    audio = SimpleUploadedFile("whatever.exe", WEBM, content_type="video/x-anything")
    r = send(token, text_1="  By the canal in a narrowboat.  ", audio_2=audio)
    assert r.status_code == 201
    assert "gone to Sam" in r.json()["thanks"]
    reply = StoryReply.objects.get()
    assert reply.answered_by == "May Example" and reply.status == "waiting"
    assert "private family archive" in reply.consent_notice
    first, second = reply.answers.all()
    assert first.text == "By the canal in a narrowboat." and not first.audio
    assert second.question == "How did your parents meet?"
    assert second.audio_type == "audio/webm"  # from the bytes, not the name or header
    assert second.audio_sha256 == hashlib.sha256(WEBM).hexdigest()
    assert "whatever" not in second.audio.name
    # Nothing has reached the archive yet.
    assert FileAsset.objects.count() == 0
    assert AuditLog.objects.filter(action="story.reply").exists()


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"name": ""}, "Add your name"),
        ({"consent": "false"}, "Tick the box"),
        ({}, "at least one question"),
        (
            {"audio_1": SimpleUploadedFile("a.webm", b"<script>alert(1)</script>")},
            "couldn't be read",
        ),
    ],
)
def test_bad_answers_are_refused(alice_client, project, fields, message):
    token = token_of(ask(alice_client, project))
    r = send(token, **fields)
    assert r.status_code == 422 and message in r.json()["detail"]
    assert StoryReply.objects.count() == 0


def test_recordings_have_a_size_limit(alice_client, project, monkeypatch):
    monkeypatch.setattr("interviews.stories.MAX_AUDIO_MB", 0.0001)
    token = token_of(ask(alice_client, project))
    big = SimpleUploadedFile("a.ogg", OGG + b"\x00" * 200)
    assert send(token, audio_1=big).status_code == 422


def test_closed_expired_and_full_links_stop_working(alice_client, project, monkeypatch):
    created = ask(alice_client, project).json()
    token = created["path"].rsplit("/", 1)[-1]
    monkeypatch.setattr("interviews.stories.STORY_MAX_REPLIES", 2)
    assert send(token, text_1="One").status_code == 201
    assert send(token, text_1="Two").status_code == 201
    r = send(token, text_1="Three")
    assert r.status_code == 410 and "as many times" in r.json()["detail"]
    assert Client().get(f"/api/v1/tell/{token}").json()["state"] == "full"
    assert "questions" not in Client().get(f"/api/v1/tell/{token}").json()

    other = token_of(ask(alice_client, project))
    req = StoryRequest.objects.get(token=other)
    req.expires_at = timezone.now() - timedelta(minutes=1)
    req.save()
    assert send(other, text_1="Late").status_code == 410

    third = ask(alice_client, project).json()
    closed = alice_client.post(f"/api/v1/story-requests/{third['id']}/close").json()
    assert closed["state"] == "closed"
    r = send(third["path"].rsplit("/", 1)[-1], text_1="After")
    assert r.status_code == 410 and "turned off" in r.json()["detail"]


def test_owner_reviews_and_accepts_into_the_archive(alice_client, project):
    token = token_of(ask(alice_client, project))
    send(token, text_1="By the canal.", audio_2=SimpleUploadedFile("x.ogg", OGG))
    listed = alice_client.get(f"/api/v1/projects/{project.id}/story-requests").json()
    reply = listed[0]["replies"][0]
    assert reply["status"] == "waiting"
    recorded = reply["answers"][1]
    assert recorded["has_audio"] and recorded["audio_type"] == "audio/ogg"
    audio = alice_client.get(f"/api/v1/story-answers/{recorded['id']}/audio")
    assert audio.status_code == 200 and audio["Content-Type"] == "audio/ogg"
    assert audio["X-Content-Type-Options"] == "nosniff"
    assert b"".join(audio.streaming_content) == OGG

    r = alice_client.post(f"/api/v1/story-replies/{reply['id']}/accept")
    assert r.status_code == 200 and r.json()["status"] == "accepted"
    files = FileAsset.objects.filter(project=project).order_by("kind")
    assert {f.kind for f in files} == {FileKind.AUDIO, FileKind.TEXT}
    assert all(f.folder.name == "Stories from relatives" for f in files)
    recording = files.get(kind=FileKind.AUDIO)
    assert recording.sha256 == hashlib.sha256(OGG).hexdigest()  # unchanged
    assert recording.name == f"May Example, question 2 ({timezone.now().date()}).ogg"
    assert recording.metadata["question"] == "How did your parents meet?"
    text = files.get(kind=FileKind.TEXT).original.read().decode()
    assert "1. Where did you grow up?\nBy the canal." in text
    assert "(Answered in a recording" in text
    # One copy: the waiting recording is gone once the archive has it.
    assert not StoryAnswer.objects.get(number=2).audio
    # Repeating is safe.
    alice_client.post(f"/api/v1/story-replies/{reply['id']}/accept")
    assert FileAsset.objects.filter(project=project).count() == 2
    assert alice_client.delete(f"/api/v1/story-replies/{reply['id']}").status_code == 409


def test_declining_deletes_the_answers(alice_client, project):
    token = token_of(ask(alice_client, project))
    send(token, audio_1=SimpleUploadedFile("x.webm", WEBM))
    answer = StoryAnswer.objects.get()
    stored = answer.audio.path
    reply_id = answer.reply_id
    assert alice_client.delete(f"/api/v1/story-replies/{reply_id}").status_code == 204
    assert StoryReply.objects.count() == 0 and StoryAnswer.objects.count() == 0

    assert not os.path.exists(stored)
    assert FileAsset.objects.count() == 0
    assert AuditLog.objects.filter(action="story.decline").exists()


def test_other_projects_cannot_reach_answers(alice_client, bob_client, project):
    token = token_of(ask(alice_client, project))
    send(token, audio_1=SimpleUploadedFile("x.webm", WEBM))
    answer = StoryAnswer.objects.get()
    assert bob_client.get(f"/api/v1/story-answers/{answer.id}/audio").status_code == 404
    assert Client().get(f"/api/v1/story-answers/{answer.id}/audio").status_code == 401
    req = StoryRequest.objects.get()
    assert bob_client.post(f"/api/v1/story-requests/{req.id}/close").status_code == 404
