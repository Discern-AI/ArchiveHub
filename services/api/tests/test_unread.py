"""Gaps in transcriptions: [unread] for words nobody could read, "word [?]" for guesses."""

import types

import pytest

from archive import htr
from archive.models import Derivative, FileAsset
from archive.unread import counts, note, tidy
from genealogy.explain import explain_record
from projects.models import Project

from .test_archive import jpeg_with_exif, upload


@pytest.mark.parametrize(
    "written, expected",
    [
        ("Dear Mum [?]", "Dear Mum [?]"),  # a best guess stays a guess
        ("born at [illegible] in 1840", "born at [unread] in 1840"),
        ("of [illeg.] parish, [...] [Unreadable]", "of [unread] parish, [unread] [unread]"),
        ("[?] Example of Newtown", "[unread] Example of Newtown"),  # no word before it
        ("[?] [?] the church", "[unread] [unread] the church"),
        ("line one\n[?] two", "line one\n[unread] two"),
        ("Wm. Example [?] (?) [?]", "Wm. Example [?] (?) [?]"),
    ],
)
def test_gaps_are_written_one_way(written, expected):
    assert tidy(written) == expected


def test_counts_and_note():
    text = "[unread] Example [?] of [unread] parish"
    assert counts(text) == {"unread": 2, "unsure": 1}
    assert note(text) == (
        "AI transcription. 2 words couldn't be read (marked [unread]); "
        "1 reading is a best guess (marked [?]). Check it against the original."
    )
    assert note("All clear") == "AI transcription. Check it against the original."


@pytest.mark.django_db
def test_handwriting_reading_is_tidied_and_counted(alice, alice_client, monkeypatch):
    project = Project.objects.create(owner=alice, title="Synthetic letters")
    reply = types.SimpleNamespace(
        stop_reason="end_turn",
        model="claude-test",
        content=[types.SimpleNamespace(type="text", text="To [illegible] Example [?], 1871")],
    )
    fake = types.SimpleNamespace(
        beta=types.SimpleNamespace(messages=types.SimpleNamespace(create=lambda **kw: reply))
    )
    monkeypatch.setattr("anthropic.Anthropic", lambda: fake)
    upload(alice_client, project, "letter.jpg", jpeg_with_exif())
    f = FileAsset.objects.get()
    job = alice_client.post(
        f"/api/v1/files/{f.id}/jobs", {"kind": "handwriting"}, content_type="application/json"
    ).json()
    done = alice_client.post(f"/api/v1/jobs/{job['id']}/confirm").json()
    assert done["status"] == "done", done
    d = Derivative.objects.get(method="ai_handwriting")
    assert d.text == "To [unread] Example [?], 1871"
    assert "1 word couldn't be read" in d.note and "1 reading is a best guess" in d.note
    assert "[unread] for each word" in htr.PROMPT and "Never guess" in htr.PROMPT


@pytest.mark.django_db
def test_explain_says_what_couldnt_be_read():
    r = explain_record("Mary [unread], pauper, aged 4[?]", 1840)
    assert r["says"]["text"] == "Mary [unread], pauper, aged 4[?]"  # unchanged
    assert r["says"]["gaps"] == (
        "1 word marked [unread] couldn't be read, and 1 marked [?] is a best guess. "
        "Nothing here fills them in: check the original."
    )
    assert explain_record("Ann Example [?] and Example [?]")["says"]["gaps"].startswith(
        "2 words marked [?] are best guesses."
    )
    assert explain_record("Mary Example, pauper", 1840)["says"]["gaps"] == ""
