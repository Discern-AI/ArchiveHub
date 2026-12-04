"""WP8: forums and moderation, the directory and enquiries, and the credit ledger."""

import json

import pytest
from django.contrib.auth.models import Group
from django.core import mail
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import Client

from archive import processing
from archive.models import FileAsset, FileKind, JobKind, JobStatus, ProcessingJob
from archive.processing import JobFailed
from billing.ledger import grant
from billing.models import LedgerEntry, balance
from community.models import ForumMembership, ModerationAction, Report
from conftest import make_user
from directory.models import Listing, ListingStatus
from projects.models import Project

J = "application/json"


def post(c: Client, url: str, data=None):
    return c.post(url, json.dumps(data or {}), J)


@pytest.fixture
def carol(db):
    return make_user("carol@example.com")


@pytest.fixture
def carol_client(carol):
    c = Client()
    c.force_login(carol)
    return c


@pytest.fixture
def moderator(db):
    m = make_user("mod@example.com")
    m.groups.add(Group.objects.get(name="Moderators"))
    c = Client()
    c.force_login(m)
    return c


def join(c: Client, name: str):
    r = post(c, "/api/v1/forums/rules", {"public_name": name, "accept": True})
    assert r.status_code == 200, r.content


def start(c: Client, title="Who ran the Pigeons in 1890?", body="I've checked the 1891 census."):
    r = post(c, "/api/v1/forums/pubs-and-breweries/threads", {"title": title, "body": body})
    assert r.status_code == 201, r.content
    return r.json()


# --- Forums ----------------------------------------------------------------------------


def test_rules_and_a_public_name_come_before_posting(alice_client):
    forums = alice_client.get("/api/v1/forums").json()
    assert len(forums["rules"]) >= 5 and not forums["rules_accepted"]
    assert "pubs-and-breweries" in {c["slug"] for c in forums["categories"]}
    r = post(alice_client, "/api/v1/forums/pubs-and-breweries/threads", {"title": "x", "body": "y"})
    assert r.status_code == 403 and "rules" in r.json()["detail"]
    r = post(alice_client, "/api/v1/forums/rules", {"public_name": "a@b.com", "accept": True})
    assert r.status_code == 422
    join(alice_client, "Alice M")
    assert alice_client.get("/api/v1/forums").json()["rules_accepted"]


def test_threads_replies_and_names_without_emails(alice_client, bob_client):
    join(alice_client, "Alice M")
    join(bob_client, "Bob the Brewer")
    t = start(alice_client)
    r = post(
        bob_client, f"/api/v1/threads/{t['id']}/posts", {"body": "Try the licensing registers."}
    )
    assert r.status_code == 201
    thread = alice_client.get(f"/api/v1/threads/{t['id']}").json()
    assert [p["author"] for p in thread["posts"]] == ["Alice M", "Bob the Brewer"]
    listing = alice_client.get("/api/v1/forums/pubs-and-breweries").json()
    assert listing["threads"][0]["posts"] == 2
    raw = json.dumps([thread, listing])
    assert "@example.com" not in raw


def test_blocking_hides_their_posts_and_threads(alice_client, bob_client, bob):
    join(alice_client, "Alice M")
    join(bob_client, "Bob")
    t = start(alice_client)
    post(bob_client, f"/api/v1/threads/{t['id']}/posts", {"body": "Rude reply"})
    bob_thread = start(bob_client, title="Bob's thread")
    assert post(alice_client, f"/api/v1/blocks/{bob.id}").status_code == 201
    thread = alice_client.get(f"/api/v1/threads/{t['id']}").json()
    assert thread["posts"][1]["from_blocked"] and thread["posts"][1]["body"] == ""
    threads = alice_client.get("/api/v1/forums/pubs-and-breweries").json()["threads"]
    assert bob_thread["id"] not in {x["id"] for x in threads}
    assert alice_client.get(f"/api/v1/threads/{bob_thread['id']}").status_code == 404
    assert alice_client.delete(f"/api/v1/blocks/{bob.id}").status_code == 204


def test_reports_moderation_and_the_log(alice_client, bob_client, bob, moderator):
    join(alice_client, "Alice M")
    join(bob_client, "Bob")
    t = start(alice_client)
    r = post(
        bob_client, f"/api/v1/threads/{t['id']}/posts", {"body": "Her mum's address is 4 X St"}
    )
    bad = r.json()["id"]
    report = {"kind": "post", "object_id": bad, "reason": "living_person", "detail": "address"}
    assert post(alice_client, "/api/v1/reports", report).status_code == 201
    assert post(alice_client, "/api/v1/reports", report).status_code == 201  # no duplicate
    assert Report.objects.count() == 1

    assert alice_client.get("/api/v1/moderation/reports").status_code == 403
    queue = moderator.get("/api/v1/moderation/reports").json()
    assert queue[0]["item"]["text"].startswith("Her mum's")
    r = post(moderator, f"/api/v1/moderation/post/{bad}", {"action": "hide", "reason": "Rule 2"})
    assert r.status_code == 200
    assert Report.objects.get().status == "actioned"

    seen = alice_client.get(f"/api/v1/threads/{t['id']}").json()["posts"][1]
    assert seen["hidden"] and seen["body"] == "" and "Rule 2" in seen["hidden_note"]
    assert moderator.get(f"/api/v1/threads/{t['id']}").json()["posts"][1]["body"]

    r = post(
        moderator, f"/api/v1/moderation/thread/{t['id']}", {"action": "lock", "reason": "Done"}
    )
    assert r.status_code == 200
    r = post(bob_client, f"/api/v1/threads/{t['id']}/posts", {"body": "more"})
    assert r.status_code == 409

    r = post(
        moderator, f"/api/v1/moderation/users/{bob.id}/suspend", {"days": 7, "reason": "Rule 2"}
    )
    assert r.status_code == 200
    r = post(bob_client, "/api/v1/forums/local-areas/threads", {"title": "Hi", "body": "Hello"})
    assert r.status_code == 403 and "paused" in r.json()["detail"]

    log = moderator.get("/api/v1/moderation/log").json()
    assert [a["action"] for a in log] == ["suspend_7d", "lock", "hide"]
    a = ModerationAction.objects.first()
    with pytest.raises(ValueError):
        a.save()
    with pytest.raises(ValueError):
        a.delete()


def test_you_can_only_report_what_you_can_see(alice_client, bob_client):
    join(bob_client, "Bob")
    t = start(bob_client)
    bob_client.post(f"/api/v1/blocks/{ForumMembership.objects.first().user_id}")  # self: ignored
    r = post(alice_client, "/api/v1/reports",
             {"kind": "thread", "object_id": "00000000-0000-0000-0000-000000000000",
              "reason": "spam"})  # fmt: skip
    assert r.status_code == 404
    r = post(
        alice_client, "/api/v1/reports", {"kind": "thread", "object_id": t["id"], "reason": "spam"}
    )
    assert r.status_code == 201


def test_daily_post_limit(alice_client, settings):
    settings.FORUM_POSTS_PER_DAY = 2
    join(alice_client, "Alice M")
    t = start(alice_client)
    assert post(alice_client, f"/api/v1/threads/{t['id']}/posts", {"body": "2"}).status_code == 201
    assert post(alice_client, f"/api/v1/threads/{t['id']}/posts", {"body": "3"}).status_code == 429


# --- Directory and enquiries -----------------------------------------------------------

LISTING = {
    "kind": "historian",
    "name": "Newbury pub histories",
    "summary": "Thirty years researching Newbury's inns, licensees and breweries.",
    "topics": ["pubs", "breweries"],
    "period": "1750–1950",
    "offers": ["enquiries", "talks"],
    "fees": "Talks £40",
    "area_name": "Newbury and Thatcham",
    "latitude": 51.4014,
    "longitude": -1.3231,
    "radius_km": 12,
}


def make_listing(c: Client, **over) -> dict:
    r = post(c, "/api/v1/me/listings", {**LISTING, **over})
    assert r.status_code == 201, r.content
    return r.json()


def test_listings_start_as_drafts_and_are_checked(alice_client, bob_client):
    x = make_listing(alice_client, summary="Email me at a@b.com about pubs and inns please.")
    assert x["status"] == "draft" and any("email" in p for p in x["problems"])
    assert bob_client.get(f"/api/v1/directory/{x['id']}").status_code == 404
    r = post(alice_client, f"/api/v1/me/listings/{x['id']}/publish")
    assert r.status_code == 422
    r = alice_client.put(f"/api/v1/me/listings/{x['id']}", json.dumps(LISTING), J)
    assert r.json()["problems"] == []
    assert post(alice_client, f"/api/v1/me/listings/{x['id']}/publish").json()["status"] == "live"
    seen = bob_client.get(f"/api/v1/directory/{x['id']}").json()
    assert seen["name"] == LISTING["name"] and not seen["tips_available"]
    assert "alice@example.com" not in json.dumps(seen)


def test_finding_someone_who_covers_a_place(alice_client, bob_client, carol_client):
    a = make_listing(alice_client)
    post(alice_client, f"/api/v1/me/listings/{a['id']}/publish")
    far = make_listing(carol_client, name="Reading archive help", area_name="Reading",
                       latitude=51.4543, longitude=-0.9781, radius_km=5)  # fmt: skip
    post(carol_client, f"/api/v1/me/listings/{far['id']}/publish")
    # Cheap Street, Newbury
    found = bob_client.get("/api/v1/directory?lat=51.4005&lon=-1.3235").json()["listings"]
    assert [x["name"] for x in found] == ["Newbury pub histories", "Reading archive help"]
    assert found[0]["covers"] and not found[1]["covers"]
    assert bob_client.get("/api/v1/directory?q=breweries").json()["listings"][0]["id"] == a["id"]
    assert bob_client.get("/api/v1/directory?offer=walks").json()["listings"] == []
    features = bob_client.get("/api/v1/map/listings").json()["features"]
    assert {f["properties"]["radius_km"] for f in features} == {12, 5}


def test_enquiries_end_to_end(alice_client, bob_client, carol_client, alice):
    x = make_listing(alice_client)
    post(alice_client, f"/api/v1/me/listings/{x['id']}/publish")
    assert post(alice_client, f"/api/v1/directory/{x['id']}/enquiries",
                {"subject": "s", "body": "b"}).status_code == 422  # own listing  # fmt: skip
    r = post(bob_client, f"/api/v1/directory/{x['id']}/enquiries",
             {"subject": "The Pigeons", "body": "Do you know who held the licence in 1890?"})  # fmt: skip
    assert r.status_code == 201
    e = r.json()
    # The owner is told by email, with a link but not the message.
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["alice@example.com"]
    assert f"/enquiries/{e['id']}" in mail.outbox[0].body
    assert "licence in 1890" not in mail.outbox[0].body

    inbox = alice_client.get("/api/v1/enquiries").json()
    assert inbox[0]["role"] == "received" and inbox[0]["unread"]
    thread = alice_client.get(f"/api/v1/enquiries/{e['id']}").json()
    assert thread["messages"][0]["body"].startswith("Do you know")
    assert "bob@example.com" not in json.dumps(thread)
    assert not alice_client.get("/api/v1/enquiries").json()[0]["unread"]

    r = post(alice_client, f"/api/v1/enquiries/{e['id']}/messages", {"body": "Yes: J. Smith."})
    assert r.status_code == 201 and mail.outbox[-1].to == ["bob@example.com"]
    assert bob_client.get("/api/v1/enquiries").json()[0]["unread"]
    assert carol_client.get(f"/api/v1/enquiries/{e['id']}").status_code == 404

    msg = thread["messages"][0]["id"]
    assert post(alice_client, "/api/v1/reports",
                {"kind": "message", "object_id": msg, "reason": "spam"}).status_code == 201  # fmt: skip
    assert post(carol_client, "/api/v1/reports",
                {"kind": "message", "object_id": msg, "reason": "spam"}).status_code == 404  # fmt: skip

    post(bob_client, f"/api/v1/enquiries/{e['id']}/close")
    r = post(alice_client, f"/api/v1/enquiries/{e['id']}/messages", {"body": "One more"})
    assert r.status_code == 409


def test_blocks_stop_enquiries_and_limits_apply(alice_client, bob_client, alice, bob, settings):
    x = make_listing(alice_client)
    post(alice_client, f"/api/v1/me/listings/{x['id']}/publish")
    post(alice_client, f"/api/v1/blocks/{bob.id}")
    r = post(bob_client, f"/api/v1/directory/{x['id']}/enquiries", {"subject": "a", "body": "b"})
    assert r.status_code == 403
    assert bob_client.get(f"/api/v1/directory/{x['id']}").status_code == 404
    assert bob_client.get("/api/v1/directory").json()["listings"] == []
    alice_client.delete(f"/api/v1/blocks/{bob.id}")
    settings.ENQUIRIES_PER_DAY = 1
    post(bob_client, f"/api/v1/directory/{x['id']}/enquiries", {"subject": "a", "body": "b"})
    r = post(bob_client, f"/api/v1/directory/{x['id']}/enquiries", {"subject": "a", "body": "b"})
    assert r.status_code == 429


def test_moderators_can_hide_a_listing(alice_client, moderator):
    x = make_listing(alice_client)
    post(alice_client, f"/api/v1/me/listings/{x['id']}/publish")
    r = post(
        moderator, f"/api/v1/moderation/listing/{x['id']}", {"action": "hide", "reason": "Scam"}
    )
    assert r.status_code == 200
    assert Listing.objects.get().status == ListingStatus.HIDDEN
    r = post(alice_client, f"/api/v1/me/listings/{x['id']}/publish")
    assert r.status_code == 409 and "Scam" in r.json()["detail"]


def test_tips_and_buying_credits_say_they_are_not_set_up(alice_client, bob_client):
    x = make_listing(alice_client)
    r = post(bob_client, f"/api/v1/directory/{x['id']}/tips")
    assert r.status_code == 503 and "payment provider" in r.json()["detail"]
    r = post(bob_client, "/api/v1/credits/purchase")
    assert r.status_code == 503 and "Nothing has been charged" in r.json()["detail"]


# --- Credits ---------------------------------------------------------------------------


@pytest.fixture
def ocr_job(alice):
    project = Project.objects.create(owner=alice, title="Letters")
    f = FileAsset(project=project, name="letter.png", size=3, sha256="x", kind=FileKind.IMAGE,
                  content_type="image/png", uploaded_by=alice, page_count=2)  # fmt: skip
    f.original.save("letter.png", ContentFile(b"png"), save=False)
    f.save()
    return ProcessingJob.objects.create(
        file=f, kind=JobKind.OCR, status=JobStatus.AWAITING_CONFIRMATION,
        requested_by=alice, estimate_credits=4,
    )  # fmt: skip


def test_not_charging_by_default(alice_client, ocr_job, monkeypatch):
    monkeypatch.setattr(processing, "_ocr", lambda f: {"characters": 0})
    r = post(alice_client, f"/api/v1/jobs/{ocr_job.id}/confirm")
    assert r.status_code == 200
    assert LedgerEntry.objects.count() == 0
    data = alice_client.get("/api/v1/credits").json()
    assert data["balance"] == 0 and not data["charging"] and "aren't being charged" in data["note"]


def test_charging_refunds_and_never_twice(alice_client, alice, ocr_job, settings, monkeypatch):
    settings.CREDITS_CHARGING = True
    r = post(alice_client, f"/api/v1/jobs/{ocr_job.id}/confirm")
    assert r.status_code == 402 and "needs 4 credits and you have 0" in r.json()["detail"]
    ocr_job.refresh_from_db()
    assert ocr_job.status == JobStatus.AWAITING_CONFIRMATION

    grant(alice, 10, "Pilot", key="pilot:alice")
    assert grant(alice, 10, "Pilot", key="pilot:alice") is None  # same key: once only

    def fail(f):
        raise JobFailed("OCR isn't installed.")

    monkeypatch.setattr(processing, "_ocr", fail)
    r = post(alice_client, f"/api/v1/jobs/{ocr_job.id}/confirm")
    assert r.status_code == 200 and r.json()["status"] == "failed"
    kinds = [e["kind"] for e in alice_client.get("/api/v1/credits").json()["entries"]]
    assert kinds == ["refund", "spend", "grant"]
    assert balance(alice) == 10
    from billing.ledger import refund_job

    assert refund_job(ocr_job, "again") is False
    e = LedgerEntry.objects.first()
    with pytest.raises(ValueError):
        e.save()
    with pytest.raises(ValueError):
        e.delete()


def test_cancelling_a_queued_job_refunds(alice_client, alice, ocr_job, settings, monkeypatch):
    settings.CREDITS_CHARGING = True
    settings.JOBS_BACKEND = "thread-never-runs"
    monkeypatch.setattr("archive.jobs.enqueue", lambda job_id: None)
    monkeypatch.setattr("archive.processing.enqueue", lambda job_id: None, raising=False)
    grant(alice, 5, "Pilot", key="pilot:a")
    post(alice_client, f"/api/v1/jobs/{ocr_job.id}/confirm")
    assert balance(alice) == 1
    assert post(alice_client, f"/api/v1/jobs/{ocr_job.id}/cancel").json()["status"] == "cancelled"
    assert balance(alice) == 5


def test_grant_command(alice):
    call_command("grant_credits", "alice@example.com", "25", "Pilot tester")
    assert balance(alice) == 25


# --- Search ----------------------------------------------------------------------------


def test_search_finds_forum_threads_and_services(alice_client, bob_client):
    join(alice_client, "Alice M")
    start(alice_client, title="Licensees of the Pigeons")
    x = make_listing(alice_client)
    post(alice_client, f"/api/v1/me/listings/{x['id']}/publish")
    groups = {g["key"]: g for g in bob_client.get("/api/v1/search?q=pigeons").json()["groups"]}
    assert groups["forums"]["results"][0]["title"] == "Licensees of the Pigeons"
    groups = {g["key"]: g for g in bob_client.get("/api/v1/search?q=breweries").json()["groups"]}
    assert groups["services"]["results"][0]["link"] == f"/directory/{x['id']}"


# --- Assistant -------------------------------------------------------------------------


def test_assistant_finds_providers_near_a_place(alice_client, bob, carol_client):
    from assistant.tools import ToolKit
    from history.models import Place

    Place.objects.create(key="thatcham-test", name="Thatcham", latitude=51.405, longitude=-1.264)
    a = make_listing(alice_client)
    post(alice_client, f"/api/v1/me/listings/{a['id']}/publish")
    far = make_listing(carol_client, name="Reading archive help", area_name="Reading",
                       latitude=51.4543, longitude=-0.9781, radius_km=5)  # fmt: skip
    post(carol_client, f"/api/v1/me/listings/{far['id']}/publish")
    kit = ToolKit(user=bob)
    out, error = kit.run("find_service_provider", {"topic": "pubs", "place": "Thatcham"})
    data = json.loads(out)
    assert not error and [r["name"] for r in data["results"]][0] == "Newbury pub histories"
    assert data["results"][0]["covers_the_place"] and "not checked" in data["note"]
    cite = kit.cited_in(f"[{data['results'][0]['cite']}]")[0]
    assert cite["url"] == f"/directory/{a['id']}"
    out, _ = kit.run("find_service_provider", {"place": "Atlantis"})
    assert "Couldn't locate" in json.loads(out)["place_note"]


def test_locating_a_place_for_listings_and_search(alice_client, bob_client):
    from history.models import Place

    Place.objects.create(key="thatcham-loc", name="Thatcham", latitude=51.405, longitude=-1.264)
    r = alice_client.get("/api/v1/locate-place?q=Thatcham, Berkshire").json()
    assert r["latitude"] == 51.405
    assert alice_client.get("/api/v1/locate-place?q=Atlantis").status_code == 404
    x = make_listing(alice_client)
    post(alice_client, f"/api/v1/me/listings/{x['id']}/publish")
    found = bob_client.get("/api/v1/directory?place=Thatcham").json()
    assert found["listings"][0]["covers"] and found["place_note"] is None
    assert (
        "Couldn't find" in bob_client.get("/api/v1/directory?place=Atlantis").json()["place_note"]
    )
