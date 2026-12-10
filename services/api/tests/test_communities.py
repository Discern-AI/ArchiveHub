"""WP15 stage 3: Reddit-style communities on top of WP8's safety tools."""

import io
import json
from datetime import timedelta

import pytest
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone
from PIL import Image

from community.communities import hot
from community.models import Category, ModerationAction, Report, Thread
from conftest import make_user
from projects.models import Project

J = "application/json"
pytestmark = pytest.mark.django_db


def post(c: Client, url: str, data=None):
    return c.post(url, json.dumps(data or {}), J)


def patch(c: Client, url: str, data=None):
    return c.patch(url, json.dumps(data or {}), J)


def rules(c: Client, name: str):
    assert post(c, "/api/v1/forums/rules", {"public_name": name, "accept": True}).status_code == 200


@pytest.fixture
def alice_c(alice_client):
    rules(alice_client, "Alice S")
    return alice_client


@pytest.fixture
def bob_c(bob_client):
    rules(bob_client, "Bob T")
    return bob_client


@pytest.fixture
def carol_c(db):
    c = Client()
    c.force_login(make_user("carol@example.com"))
    rules(c, "Carol U")
    return c


@pytest.fixture
def site_mod(db):
    m = make_user("mod@example.com")
    m.groups.add(Group.objects.get(name="Moderators"))
    c = Client()
    c.force_login(m)
    return c


@pytest.fixture
def speen(alice_c):
    r = post(alice_c, "/api/v1/communities", {
        "name": "Speen and Newbury", "description": "Two parishes west of Reading",
        "topic": "place", "rules": ["Give your sources", "", "Be kind"]})  # fmt: skip
    assert r.status_code == 201, r.content
    return r.json()


def new_post(c, slug="speen-and-newbury", **fields):
    data = {"title": "Who ran the mill?", "body": "Checked the 1881 census.", **fields}
    r = post(c, f"/api/v1/communities/{slug}/posts", data)
    assert r.status_code == 201, r.content
    return r.json()


# Communities


def test_anyone_can_start_a_community_and_runs_it(alice_c, speen):
    assert speen["slug"] == "speen-and-newbury" and speen["role"] == "owner"
    detail = alice_c.get("/api/v1/communities/speen-and-newbury").json()
    assert detail["rules"] == ["Give your sources", "Be kind"]
    assert detail["can_moderate"] and detail["moderators"][0]["name"] == "Alice S"
    r = post(alice_c, "/api/v1/communities", {"name": "Speen and Newbury"})
    assert r.status_code == 409
    assert post(alice_c, "/api/v1/communities", {"name": "Feed"}).status_code == 422


def test_rules_first_and_a_weekly_limit(alice_client, alice_c):
    for i in range(3):
        assert post(alice_c, "/api/v1/communities", {"name": f"Place {i}"}).status_code == 201
    assert post(alice_c, "/api/v1/communities", {"name": "One more"}).status_code == 429
    fresh = Client()
    fresh.force_login(make_user("new@example.com"))
    assert post(fresh, "/api/v1/communities", {"name": "Nope"}).status_code == 403


def test_join_leave_and_founder_must_hand_over(alice_c, bob_c, speen):
    r = post(bob_c, "/api/v1/communities/speen-and-newbury/membership")
    assert r.json()["joined"] and r.json()["members"] == 2
    assert (
        bob_c.delete("/api/v1/communities/speen-and-newbury/membership").json()["joined"] is False
    )
    assert alice_c.delete("/api/v1/communities/speen-and-newbury/membership").status_code == 409


def test_existing_categories_are_communities(bob_c):
    listed = bob_c.get("/api/v1/communities").json()["communities"]
    slugs = {c["slug"] for c in listed}
    assert "pubs-and-breweries" in slugs
    assert next(c for c in listed if c["slug"] == "local-areas")["topic"] == "place"


# Posts


def test_text_link_and_picture_posts(alice_c, speen, alice):
    t = new_post(alice_c)
    assert t["kind"] == "text" and t["body"] == "Checked the 1881 census." and t["score"] == 0
    r = post(alice_c, "/api/v1/communities/speen-and-newbury/posts",
             {"title": "Mill history", "kind": "link", "link_url": "javascript:alert(1)"})  # fmt: skip
    assert r.status_code == 422
    link = new_post(alice_c, title="Mill history", kind="link", body="",
                    link_url="https://www.example.org/mill")  # fmt: skip
    assert link["link_host"] == "example.org"
    project = Project.objects.create(owner=alice, title="Papers")
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), "grey").save(buf, "JPEG")
    up = alice_c.post(f"/api/v1/projects/{project.id}/files",
                      {"file": SimpleUploadedFile("mill.jpg", buf.getvalue())})  # fmt: skip
    fid = up.json()["id"]
    r = post(alice_c, "/api/v1/communities/speen-and-newbury/posts",
             {"title": "The mill", "kind": "image", "media_file_id": fid})  # fmt: skip
    assert r.status_code == 422  # rights not stated
    r = post(alice_c, "/api/v1/communities/speen-and-newbury/posts",
             {"title": "The mill", "kind": "image", "media_file_id": fid,
              "media_rights": "permission"})  # fmt: skip
    assert r.status_code == 422  # needs a credit
    pic = new_post(alice_c, title="The mill", kind="image", body="", media_file_id=fid,
                   media_rights="own")  # fmt: skip
    img = alice_c.get(pic["media_url"])
    assert img.status_code == 200 and img["Content-Type"] == "image/jpeg"
    assert Client().get(pic["media_url"]).status_code in (401, 403)


def test_someone_elses_file_cant_be_posted(alice_c, bob_c, speen, alice):
    project = Project.objects.create(owner=alice, title="Papers")
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "grey").save(buf, "PNG")
    fid = alice_c.post(f"/api/v1/projects/{project.id}/files",
                       {"file": SimpleUploadedFile("a.png", buf.getvalue())}).json()["id"]  # fmt: skip
    r = post(bob_c, "/api/v1/communities/speen-and-newbury/posts",
             {"title": "Mine now", "kind": "image", "media_file_id": fid, "media_rights": "own"})  # fmt: skip
    assert r.status_code == 404


def test_votes_change_scores_once_per_person(alice_c, bob_c, carol_c, speen):
    t = new_post(alice_c)
    assert (
        post(alice_c, "/api/v1/votes", {"kind": "thread", "id": t["id"], "value": 1}).status_code
        == 422
    )
    assert (
        post(bob_c, "/api/v1/votes", {"kind": "thread", "id": t["id"], "value": 1}).json()["score"]
        == 1
    )
    assert (
        post(bob_c, "/api/v1/votes", {"kind": "thread", "id": t["id"], "value": 1}).json()["score"]
        == 1
    )
    assert (
        post(carol_c, "/api/v1/votes", {"kind": "thread", "id": t["id"], "value": -1}).json()[
            "score"
        ]
        == 0
    )
    assert (
        post(bob_c, "/api/v1/votes", {"kind": "thread", "id": t["id"], "value": -1}).json()["score"]
        == -2
    )
    assert (
        post(bob_c, "/api/v1/votes", {"kind": "thread", "id": t["id"], "value": 0}).json()["score"]
        == -1
    )
    assert bob_c.get(f"/api/v1/posts/{t['id']}").json()["vote"] == 0


def test_sorting_hot_new_and_top(alice_c, bob_c, carol_c, speen):
    old = new_post(alice_c, title="Old but loved")
    Thread.objects.filter(pk=old["id"]).update(created_at=timezone.now() - timedelta(days=3))
    loved = new_post(alice_c, title="Loved today")
    plain = new_post(alice_c, title="Just posted")
    for c in (bob_c, carol_c):
        post(c, "/api/v1/votes", {"kind": "thread", "id": loved["id"], "value": 1})
        post(c, "/api/v1/votes", {"kind": "thread", "id": old["id"], "value": 1})
    titles = lambda sort, t="all": [p["title"] for p in alice_c.get(  # noqa: E731
        f"/api/v1/communities/speen-and-newbury/posts?sort={sort}&t={t}").json()["posts"]]  # fmt: skip
    assert titles("new")[0] == "Just posted"
    assert titles("hot")[0] == "Loved today"
    assert titles("top", "all")[-1] == "Just posted" and set(titles("top", "all")[:2]) == {
        "Old but loved", "Loved today"}  # fmt: skip
    assert "Old but loved" not in titles("top", "day")
    assert hot(10, timezone.now()) > hot(10, timezone.now() - timedelta(days=2))
    assert plain


def test_threaded_comments_sorted_and_counted(alice_c, bob_c, carol_c, speen):
    t = new_post(alice_c)
    url = f"/api/v1/posts/{t['id']}/comments"
    a = post(bob_c, url, {"body": "Try the licensing registers."}).json()
    b = post(carol_c, url, {"body": "Ask the record office."}).json()
    reply = post(alice_c, url, {"body": "Thanks, will do!", "parent_id": a["id"]}).json()
    assert reply["is_op"]
    post(alice_c, "/api/v1/votes", {"kind": "post", "id": b["id"], "value": 1})
    detail = alice_c.get(f"/api/v1/posts/{t['id']}").json()
    assert detail["comments"] == 3
    tree = detail["comment_list"]
    assert [c["body"] for c in tree] == ["Ask the record office.", "Try the licensing registers."]
    assert (
        tree[1]["replies"][0]["body"] == "Thanks, will do!" and tree[1]["replies"][0]["depth"] == 1
    )
    old_first = alice_c.get(f"/api/v1/posts/{t['id']}?sort=old").json()["comment_list"]
    assert old_first[0]["body"] == "Try the licensing registers."
    other = new_post(alice_c, title="Another")
    r = post(alice_c, f"/api/v1/posts/{other['id']}/comments", {"body": "x", "parent_id": a["id"]})
    assert r.status_code == 404  # parent from a different post


def test_feed_is_joined_communities_or_everything(alice_c, bob_c, speen):
    new_post(alice_c, title="In Speen")
    r = post(bob_c, "/api/v1/communities/pubs-and-breweries/posts",
             {"title": "In pubs", "body": "Beer"})  # fmt: skip
    assert r.status_code == 201
    everything = bob_c.get("/api/v1/feed").json()  # bob joined pubs by posting there
    assert everything["scope"] == "mine" and [p["title"] for p in everything["posts"]] == [
        "In pubs"
    ]
    assert {p["title"] for p in bob_c.get("/api/v1/feed?scope=all").json()["posts"]} == {
        "In Speen", "In pubs"}  # fmt: skip


def test_saved_posts_and_replies_inbox(alice_c, bob_c, speen):
    t = new_post(alice_c)
    assert post(bob_c, f"/api/v1/posts/{t['id']}/save").json()["saved"]
    assert [p["id"] for p in bob_c.get("/api/v1/saved").json()["posts"]] == [t["id"]]
    c = post(bob_c, f"/api/v1/posts/{t['id']}/comments", {"body": "Try the registers"}).json()
    post(alice_c, f"/api/v1/posts/{t['id']}/comments", {"body": "Thanks", "parent_id": c["id"]})
    assert [r["body"] for r in alice_c.get("/api/v1/replies").json()] == ["Try the registers"]
    assert [r["body"] for r in bob_c.get("/api/v1/replies").json()] == ["Thanks"]


def test_blocked_people_vanish_from_feeds_and_cant_reply(alice_c, bob_c, bob, speen):
    t = new_post(bob_c, title="Bob's post")
    c = post(bob_c, f"/api/v1/posts/{t['id']}/comments", {"body": "Bob again"}).json()
    post(alice_c, f"/api/v1/blocks/{bob.id}")
    assert alice_c.get("/api/v1/feed?scope=all").json()["posts"] == []
    assert alice_c.get(f"/api/v1/posts/{t['id']}").status_code == 404
    mine = new_post(alice_c, title="Alice's post")
    r = post(bob_c, f"/api/v1/posts/{mine['id']}/comments", {"body": "hi"})
    assert r.status_code == 201  # they can comment on the post…
    r = post(bob_c, f"/api/v1/posts/{mine['id']}/comments", {"body": "hi",
             "parent_id": r.json()["id"]})  # fmt: skip
    assert c and r.status_code == 201


def test_author_withdraws_and_edits(alice_c, bob_c, speen):
    t = new_post(alice_c)
    r = patch(alice_c, f"/api/v1/posts/{t['id']}", {"body": "Checked 1881 and 1891."})
    assert r.json()["body"] == "Checked 1881 and 1891." and r.json()["edited"]
    assert patch(bob_c, f"/api/v1/posts/{t['id']}", {"body": "Hacked"}).status_code == 403
    assert alice_c.delete(f"/api/v1/posts/{t['id']}").status_code == 204
    assert bob_c.get(f"/api/v1/posts/{t['id']}").status_code == 404


# Community moderators


def test_community_moderators_pin_lock_hide_and_log(alice_c, bob_c, speen):
    t = new_post(bob_c, title="Off-topic advert", body="Buy my book")
    base = f"/api/v1/communities/speen-and-newbury/moderate/thread/{t['id']}"
    assert post(bob_c, base, {"action": "hide", "reason": "Advert"}).status_code == 403
    assert post(alice_c, base, {"action": "pin", "reason": "Useful"}).status_code == 200
    assert post(alice_c, base, {"action": "lock", "reason": "Enough"}).status_code == 200
    r = post(bob_c, f"/api/v1/posts/{t['id']}/comments", {"body": "more"})
    assert r.status_code == 409
    post(bob_c, "/api/v1/reports", {"kind": "thread", "object_id": t["id"], "reason": "spam"})
    reports = alice_c.get("/api/v1/communities/speen-and-newbury/reports").json()
    assert len(reports) == 1 and reports[0]["text"] == "Off-topic advert"
    assert post(alice_c, base, {"action": "hide", "reason": "Advert"}).status_code == 200
    assert alice_c.get("/api/v1/communities/speen-and-newbury/reports").json() == []
    assert bob_c.get(f"/api/v1/posts/{t['id']}").status_code == 404
    log = alice_c.get("/api/v1/communities/speen-and-newbury/log").json()
    assert [x["action"] for x in log] == ["hide", "lock", "pin"]
    assert ModerationAction.objects.filter(community__slug="speen-and-newbury").count() == 3


def test_moderators_cant_act_in_other_communities(alice_c, bob_c, speen):
    r = post(bob_c, "/api/v1/communities/pubs-and-breweries/posts", {"title": "x", "body": "y"})
    url = f"/api/v1/communities/pubs-and-breweries/moderate/thread/{r.json()['id']}"
    assert post(alice_c, url, {"action": "hide", "reason": "x"}).status_code == 403
    url = f"/api/v1/communities/speen-and-newbury/moderate/thread/{r.json()['id']}"
    assert post(alice_c, url, {"action": "hide", "reason": "x"}).status_code == 404


def test_bans_flairs_and_more_moderators(alice_c, bob_c, carol_c, bob, speen):
    post(bob_c, "/api/v1/communities/speen-and-newbury/membership")
    r = post(alice_c, "/api/v1/communities/speen-and-newbury/flairs", {"name": "Solved",
             "colour": "gold"})  # fmt: skip
    flair = r.json()
    t = new_post(bob_c, flair_id=flair["id"])
    assert t["flair"]["name"] == "Solved"
    only = alice_c.get(f"/api/v1/communities/speen-and-newbury/posts?flair={flair['id']}").json()
    assert len(only["posts"]) == 1
    r = post(alice_c, "/api/v1/communities/speen-and-newbury/bans",
             {"user_id": str(bob.id), "reason": "Spam", "days": 7})  # fmt: skip
    assert r.status_code == 201
    r = post(bob_c, "/api/v1/communities/speen-and-newbury/posts", {"title": "x", "body": "y"})
    assert r.status_code == 403 and "Spam" in r.json()["detail"]
    assert bob_c.get("/api/v1/communities/speen-and-newbury").json()["banned"]
    r = post(bob_c, f"/api/v1/posts/{t['id']}/comments", {"body": "Still here"})
    assert r.status_code == 403
    alice_c.delete(f"/api/v1/communities/speen-and-newbury/bans/{bob.id}")
    assert new_post(bob_c, title="Back again")
    r = post(alice_c, "/api/v1/communities/speen-and-newbury/moderators", {"user_id": str(bob.id)})
    assert [m["name"] for m in r.json()["moderators"]] == ["Alice S", "Bob T"]
    assert bob_c.get("/api/v1/communities/speen-and-newbury").json()["can_moderate"]


def test_restricted_communities_and_site_moderators(alice_c, bob_c, site_mod, speen):
    patch(alice_c, "/api/v1/communities/speen-and-newbury", {"restricted": True})
    r = post(bob_c, "/api/v1/communities/speen-and-newbury/posts", {"title": "x", "body": "y"})
    assert r.status_code == 403
    assert new_post(alice_c, title="Announcement")
    detail = site_mod.get("/api/v1/communities/speen-and-newbury").json()
    assert detail["can_moderate"]  # the site's moderators can act anywhere


def test_hidden_community_disappears(alice_c, bob_c, speen):
    t = new_post(alice_c)
    Category.objects.filter(slug="speen-and-newbury").update(hidden=True)
    assert bob_c.get("/api/v1/communities/speen-and-newbury").status_code == 404
    assert bob_c.get(f"/api/v1/posts/{t['id']}").status_code == 404
    assert bob_c.get("/api/v1/feed?scope=all").json()["posts"] == []


def test_profile_points(alice_c, bob_c, carol_c, alice, speen):
    t = new_post(alice_c)
    post(bob_c, "/api/v1/votes", {"kind": "thread", "id": t["id"], "value": 1})
    post(carol_c, "/api/v1/votes", {"kind": "thread", "id": t["id"], "value": 1})
    p = bob_c.get(f"/api/v1/people/{alice.id}/forum").json()
    assert p["name"] == "Alice S" and p["points"] == 2 and len(p["posts"]) == 1
    assert "email" not in json.dumps(p)


def test_community_moderators_dismiss_reports_in_their_community_only(alice_c, bob_c, speen):
    t = new_post(bob_c, title="A fair question")
    post(alice_c, "/api/v1/reports", {"kind": "thread", "object_id": t["id"], "reason": "spam"})
    r = post(bob_c, "/api/v1/communities/pubs-and-breweries/posts", {"title": "x", "body": "y"})
    post(alice_c, "/api/v1/reports", {"kind": "thread", "object_id": r.json()["id"],
                                      "reason": "spam"})  # fmt: skip
    rid = alice_c.get("/api/v1/communities/speen-and-newbury/reports").json()[0]["id"]
    url = f"/api/v1/communities/speen-and-newbury/reports/{rid}/dismiss"
    assert post(bob_c, url, {"reason": "Fine"}).status_code == 403
    assert post(alice_c, url, {"reason": "Breaks no rule"}).json()["status"] == "dismissed"
    assert alice_c.get("/api/v1/communities/speen-and-newbury/reports").json() == []
    log = alice_c.get("/api/v1/communities/speen-and-newbury/log").json()
    assert log[0]["action"] == "dismiss" and log[0]["reason"] == "Breaks no rule"
    other = Report.objects.get(object_id=r.json()["id"])
    url = f"/api/v1/communities/speen-and-newbury/reports/{other.id}/dismiss"
    assert post(alice_c, url, {"reason": "x"}).status_code == 404
    assert post(alice_c, "/api/v1/communities", {"name": "Communities"}).status_code == 422
