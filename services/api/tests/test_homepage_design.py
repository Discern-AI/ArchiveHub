import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from assistant.tools import ToolKit
from publishing import layout as design
from publishing.models import Homepage, LayoutRevision, Post, PostRevision

pytestmark = pytest.mark.django_db
J = "application/json"


@pytest.fixture
def home(alice_client):
    r = alice_client.put("/api/v1/home", {"slug": "jane", "title": "Jane's history",
                                          "about": "I research the Smiths.", "live": True},
                         content_type=J)  # fmt: skip
    assert r.status_code == 200
    return Homepage.objects.get()


def post(client, **fields):
    r = client.post("/api/v1/home/posts", fields, content_type=J)
    assert r.status_code == 201, r.content
    return r.json()


def publish(client, p):
    r = client.post(f"/api/v1/home/posts/{p['id']}/publish", {"confirm_warnings": True},
                    content_type=J)  # fmt: skip
    assert r.status_code == 200, r.content
    return r.json()


# The layout


def test_new_homepage_gets_pages_and_widgets(home):
    pages = [p["slug"] for p in home.layout["pages"]]
    assert pages == ["", "blog", "wiki", "gallery"]
    intro = home.layout["pages"][0]["widgets"][0]
    assert intro["type"] == "intro" and intro["settings"]["text"] == "I research the Smiths."
    assert home.draft_layout == home.layout


def test_changes_are_validated():
    base = design.default_layout()
    with pytest.raises(design.LayoutError):
        design.apply(base, {"op": "add_widget", "type": "iframe"})
    with pytest.raises(design.LayoutError):
        design.apply(base, {"op": "add_widget", "type": "links",
                            "settings": {"items": [{"url": "javascript:alert(1)"}]}})  # fmt: skip
    with pytest.raises(design.LayoutError):
        design.apply(base, {"op": "remove_page", "page": ""})
    with pytest.raises(design.LayoutError):
        design.apply(base, {"op": "add_widget", "type": "text", "settings": {"script": "x"}})
    out, note = design.apply(base, {"op": "add_widget", "type": "feed", "page": "blog",
                                    "settings": {"limit": 999}})  # fmt: skip
    assert out["pages"][1]["widgets"][-1]["settings"]["limit"] == 50 and "Blog" in note
    assert base["pages"][1]["widgets"][-1]["type"] == "blog"  # the original is untouched


def test_whole_layout_validation_rebuilds_it():
    bad = {"pages": [{"slug": "", "title": "Home", "widgets": [
        {"id": "evil<", "type": "text", "width": "full", "settings": {"text": "Hi"}},
        {"id": "w000001", "type": "text", "width": "full", "settings": {}},
    ]}]}  # fmt: skip
    out = design.validate(bad)
    ids = [w["id"] for w in out["pages"][0]["widgets"]]
    assert all(i.startswith("w") and len(i) == 7 for i in ids) and len(set(ids)) == 2
    with pytest.raises(design.LayoutError):
        design.validate({"pages": [{"slug": "blog", "title": "Blog", "widgets": []}]})


def test_draft_changes_publish_and_undo(alice_client, home):
    r = alice_client.post("/api/v1/home/design/changes", {"ops": [
        {"op": "add_page", "title": "The Smiths"},
        {"op": "add_widget", "type": "timeline", "page": "the-smiths", "settings": {
            "items": [{"when": "1851", "text": "Moved to Newbury"}]}},
        {"op": "set_theme", "theme": {"accent": "plum", "font": "sans"}},
    ]}, content_type=J)  # fmt: skip
    assert r.status_code == 200, r.content
    out = r.json()
    assert out["unpublished_changes"] and len(out["notes"]) == 3
    anon = Client()
    assert anon.get("/h/jane/page/the-smiths/").status_code == 404  # still a draft
    assert alice_client.get("/h/jane/page/the-smiths/?preview=draft").status_code == 200
    assert anon.get("/h/jane/page/the-smiths/?preview=draft").status_code == 404
    alice_client.post("/api/v1/home/design/publish")
    page = anon.get("/h/jane/page/the-smiths/")
    assert page.status_code == 200 and b"Moved to Newbury" in page.content
    assert b"#6b3fa0" in page.content
    # Undo steps the draft back; publishing again would remove the page.
    alice_client.post("/api/v1/home/design/changes", {"ops": [
        {"op": "remove_page", "page": "the-smiths"}]}, content_type=J)  # fmt: skip
    assert alice_client.post("/api/v1/home/design/undo").status_code == 200
    home.refresh_from_db()
    assert any(p["slug"] == "the-smiths" for p in home.draft_layout["pages"])
    bad = alice_client.post("/api/v1/home/design/changes", {"ops": [
        {"op": "add_page", "title": "Fine"}, {"op": "add_widget", "type": "nope"}]},
        content_type=J)  # fmt: skip
    assert bad.status_code == 422
    home.refresh_from_db()
    assert not any(p["slug"] == "fine" for p in home.draft_layout["pages"])  # all or nothing


def test_editor_saves_whole_layout(alice_client, home):
    layout = home.draft_layout
    layout["pages"][0]["widgets"].reverse()
    r = alice_client.put("/api/v1/home/design", {"layout": layout}, content_type=J)
    assert r.status_code == 200
    assert r.json()["draft"]["pages"][0]["widgets"][0]["type"] == "feed"
    assert LayoutRevision.objects.filter(homepage=home).count() == 1
    r = alice_client.put("/api/v1/home/design", {"layout": {"pages": []}}, content_type=J)
    assert r.status_code == 422


def test_discard_returns_to_published(alice_client, home):
    alice_client.post("/api/v1/home/design/changes", {"ops": [{"op": "remove_page",
                      "page": "gallery"}]}, content_type=J)  # fmt: skip
    r = alice_client.post("/api/v1/home/design/discard").json()
    assert not r["unpublished_changes"]


# Kinds of post


def test_note_needs_no_title_and_shows_in_feed(alice_client, home):
    p = post(alice_client, kind="note", body="Found Grandad in the 1921 census today!")
    assert p["title"].startswith("Found Grandad") and p["kind"] == "note"
    publish(alice_client, p)
    page = Client().get("/h/jane/")
    assert b"Found Grandad in the 1921 census today!" in page.content


def test_long_note_is_blocked(alice_client, home):
    p = post(alice_client, kind="note", body="word " * 300)
    check = alice_client.post(f"/api/v1/home/posts/{p['id']}/check").json()
    assert [b["kind"] for b in check["blockers"]] == ["long"]


def test_blog_only_articles_stay_off_the_feed(alice_client, home):
    p = post(alice_client, kind="article", title="Research notes", body="Long words.",
             in_feed=False)  # fmt: skip
    publish(alice_client, p)
    anon = Client()
    assert b"Research notes" not in anon.get("/h/jane/").content
    assert b"Research notes" in anon.get("/h/jane/page/blog/").content


def test_wiki_pages_link_and_show_backlinks(alice_client, home):
    a = post(alice_client, kind="wiki", topic="person", title="Thomas Smith",
             body="Labourer. Father of [[Mary Smith|Mary]]. Lived in [[Speen]].")  # fmt: skip
    b = post(alice_client, kind="wiki", topic="person", title="Mary Smith",
             body="Born 1850. Daughter of [[Thomas Smith]].")  # fmt: skip
    publish(alice_client, a)
    anon = Client()
    page = anon.get(f"/h/jane/{a['slug']}/").content.decode()
    assert "Mary" in page and 'class="wiki"' not in page  # Mary's page isn't published yet
    assert "Speen" in page and "[[" not in page
    publish(alice_client, b)
    page = anon.get(f"/h/jane/{a['slug']}/").content.decode()
    assert f'href="/h/jane/{b["slug"]}/" class="wiki">Mary</a>' in page
    assert "Pages that link here" in page and "Mary Smith" in page
    index = anon.get("/h/jane/page/wiki/").content.decode()
    assert "A person" in index and "Thomas Smith" in index


def test_wiki_edits_keep_revisions(alice_client, home):
    p = post(alice_client, kind="wiki", topic="place", title="Speen", body="A village.")
    alice_client.patch(f"/api/v1/home/posts/{p['id']}", {"title": "Speen", "body": "A parish."},
                       content_type=J)  # fmt: skip
    revs = alice_client.get(f"/api/v1/home/posts/{p['id']}/revisions").json()
    assert [r["body"] for r in revs] == ["A village."]


def test_video_post_serves_video_and_warns(alice_client, home):
    project = alice_client.post("/api/v1/home/uploads-project").json()["id"]
    assert alice_client.post("/api/v1/home/uploads-project").json()["id"] == project  # reused
    mp4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 200
    r = alice_client.post(f"/api/v1/projects/{project}/files",
                          {"file": SimpleUploadedFile("garden.mp4", mp4)})  # fmt: skip
    assert r.status_code == 201, r.content
    file_id = r.json()["id"]
    p = post(alice_client, kind="video", title="Grandad's garden")
    check = alice_client.post(f"/api/v1/home/posts/{p['id']}/check").json()
    assert [b["kind"] for b in check["blockers"]] == ["media"]
    r = alice_client.post(f"/api/v1/home/posts/{p['id']}/images",
                          {"file_id": file_id, "rights": "own"}, content_type=J)  # fmt: skip
    assert r.status_code == 201, r.content
    check = alice_client.post(f"/api/v1/home/posts/{p['id']}/check").json()
    assert check["ok"] and "video" in [w["kind"] for w in check["warnings"]]
    anon = Client()
    assert anon.get(f"/h/jane/media/{file_id}").status_code == 404
    publish(alice_client, p)
    page = anon.get(f"/h/jane/{p['slug']}/").content.decode()
    assert f'<video src="/h/jane/media/{file_id}"' in page
    r = anon.get(f"/h/jane/media/{file_id}")
    assert r.status_code == 200 and r["Content-Type"] == "video/mp4"


def test_post_address_cannot_shadow_homepage_paths(alice_client, home):
    assert post(alice_client, title="Page")["slug"] == "page-post"


# Chat


def test_chat_changes_draft_design_only(alice, home):
    kit = ToolKit(user=alice)
    out, error = kit.run("homepage_design", {})
    assert not error and '"intro"' in out
    out, error = kit.run("change_homepage", {"changes": [
        {"op": "add_widget", "type": "links", "settings": {"items": [
            {"label": "My Bluesky", "url": "https://bsky.app/profile/jane"}]}}]})  # fmt: skip
    assert not error and '"saved": true' in out and "/homepage/design" in out
    home.refresh_from_db()
    assert home.draft_layout != home.layout
    assert LayoutRevision.objects.get().by_chat
    out, _ = kit.run("change_homepage", {"changes": [{"op": "add_widget", "type": "iframe"}]})
    assert '"saved": false' in out


def test_chat_drafts_each_kind_and_edits_a_draft(alice, home):
    kit = ToolKit(user=alice)
    out, error = kit.run("draft_post", {"kind": "wiki", "topic": "period", "title": "The 1830s",
                                        "body": "The Swing Riots."})  # fmt: skip
    assert not error
    p = Post.objects.get()
    assert (p.kind, p.topic, p.source, p.status) == ("wiki", "period", "chat", "draft")
    out, _ = kit.run("draft_post", {"kind": "wiki", "topic": "period", "title": "The 1830s",
                                    "body": "The Swing Riots of 1830.", "post_id": str(p.id)})  # fmt: skip
    p.refresh_from_db()
    assert p.body == "The Swing Riots of 1830." and PostRevision.objects.get().by_chat
    out, _ = kit.run("draft_post", {"kind": "note", "body": "x" * 1200})
    assert '"saved": false' in out
    out, _ = kit.run("draft_post", {"kind": "article", "body": "No title"})
    assert '"saved": false' in out


def test_browser_recordings_can_be_uploaded(alice_client, home):
    project = alice_client.post("/api/v1/home/uploads-project").json()["id"]
    webm = b"\x1a\x45\xdf\xa3" + b"\x00" * 200
    r = alice_client.post(f"/api/v1/projects/{project}/files",
                          {"file": SimpleUploadedFile("recording.webm", webm)})  # fmt: skip
    assert r.status_code == 201 and r.json()["kind"] == "video"
    r = alice_client.post(f"/api/v1/projects/{project}/files",
                          {"file": SimpleUploadedFile("fake.webm", b"<html>")})  # fmt: skip
    assert r.status_code == 422


def test_picture_still_being_prepared_blocks_publishing(alice_client, home):
    from archive.models import Derivative, FileAsset

    project = alice_client.post("/api/v1/home/uploads-project").json()["id"]
    r = alice_client.post(f"/api/v1/projects/{project}/files",
                          {"file": SimpleUploadedFile("mill.png", _png())})  # fmt: skip
    f = FileAsset.objects.get(pk=r.json()["id"])
    Derivative.objects.filter(file=f, kind="thumbnail").delete()  # as if not made yet
    p = post(alice_client, kind="photo", title="Mill")
    r = alice_client.post(f"/api/v1/home/posts/{p['id']}/images",
                          {"file_id": str(f.id), "rights": "own"}, content_type=J)  # fmt: skip
    assert r.status_code == 201
    check = alice_client.post(f"/api/v1/home/posts/{p['id']}/check").json()
    assert [b["kind"] for b in check["blockers"]] == ["preparing"]


def _png() -> bytes:
    import io

    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (50, 50), "grey").save(out, "PNG")
    return out.getvalue()
