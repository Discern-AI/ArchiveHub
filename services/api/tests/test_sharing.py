"""WP15 stage 4: one post, written for each platform; posting to Bluesky and Mastodon only
on the writer's confirmation. No real network: `sharing.net.call` is replaced."""

import io
import json
import socket
from urllib.parse import parse_qs, urlsplit

import pytest
from PIL import Image

from community.models import Thread
from history.models import LivingStatus, Person
from publishing.models import PostImage
from sharing import net, vault
from sharing.formats import Source, compose, compose_all, graphemes, link_facets
from sharing.models import Share, SocialAccount
from tests.test_publishing import picture

J = "application/json"
pytestmark = pytest.mark.django_db
APP_PASSWORD = "abcd-efgh-ijkl-mnop"


def post(c, url, data=None):
    return c.post(url, json.dumps(data or {}), J)


class FakeNet:
    """Answers by method and URL prefix; remembers every request."""

    def __init__(self):
        self.routes: list[tuple[str, str, object]] = []
        self.calls: list[dict] = []

    def on(self, method, prefix, handler):
        self.routes.insert(0, (method, prefix, handler))

    def __call__(self, method, url, **kw):
        self.calls.append({"method": method, "url": url, **kw})
        for m, prefix, handler in self.routes:
            if m == method and url.startswith(prefix):
                out = handler(url, kw) if callable(handler) else handler
                status, body = out
                return net.Response(status, json.dumps(body).encode())
        return net.Response(404, b"{}")

    def sent(self, fragment):
        return [c for c in self.calls if fragment in c["url"]]


@pytest.fixture
def fake(monkeypatch):
    f = FakeNet()
    monkeypatch.setattr(net, "call", f)
    monkeypatch.setattr("sharing.mastodon.time.sleep", lambda _s: None)
    return f


@pytest.fixture
def project(alice):
    from projects.models import Project

    return Project.objects.create(owner=alice, title="Family papers")


@pytest.fixture
def home(alice_client):
    r = alice_client.put("/api/v1/home", {"slug": "janes-history", "title": "Jane's history",
                                          "live": True}, content_type=J)  # fmt: skip
    assert r.status_code == 200, r.content
    return r.json()


def published(client, **fields):
    r = client.post("/api/v1/home/posts", fields, content_type=J)
    assert r.status_code == 201, r.content
    p = r.json()
    r = post(client, f"/api/v1/home/posts/{p['id']}/publish", {"confirm_warnings": True})
    assert r.status_code == 200, r.content
    return r.json()


def bluesky_routes(fake, refresh="refresh-2"):
    did = "did:plc:abc123"
    session = {"did": did, "handle": "jane.bsky.social", "accessJwt": "access",
               "refreshJwt": refresh, "active": True,
               "didDoc": {"service": [{"id": "#atproto_pds", "type": "AtprotoPersonalDataServer",
                                       "serviceEndpoint": "https://pds.example.net"}]}}  # fmt: skip
    fake.on("POST", "https://bsky.social/xrpc/com.atproto.server.createSession",
            (200, {**session, "refreshJwt": "refresh-1"}))  # fmt: skip
    fake.on("POST", "https://pds.example.net/xrpc/com.atproto.server.refreshSession",
            (200, session))  # fmt: skip
    fake.on("POST", "https://pds.example.net/xrpc/com.atproto.repo.uploadBlob",
            (200, {"blob": {"$type": "blob", "ref": {"$link": "bafy"}, "mimeType": "image/jpeg",
                            "size": 10}}))  # fmt: skip
    fake.on("POST", "https://pds.example.net/xrpc/com.atproto.repo.createRecord",
            (200, {"uri": f"at://{did}/app.bsky.feed.post/3kxyz", "cid": "bafyrei"}))  # fmt: skip
    return did


def connect_bluesky(client, fake):
    bluesky_routes(fake)
    r = post(client, "/api/v1/sharing/bluesky",
             {"handle": "@jane.bsky.social", "app_password": APP_PASSWORD})  # fmt: skip
    assert r.status_code == 201, r.content
    return r.json()


# --- Writing for each platform ---------------------------------------------------------


def src(**kw):
    base = {
        "kind": "article",
        "title": "The mill fire of 1881",
        "summary": "",
        "body": "Word " * 400,
        "link": "https://archivehub.example/h/jane/the-mill-fire/",
    }
    return Source(**{**base, **kw})  # fmt: skip


def test_each_platform_fits_its_limit_and_keeps_the_link():
    s = src()
    for v in compose_all(s):
        assert v["fits"], v["platform"]
        if v["platform"] not in ("instagram", "tiktok", "facebook", "linkedin"):
            assert s.link in v["text"], v["platform"]
    bsky = compose("bluesky", s)
    assert graphemes(bsky["text"]) <= 300 and bsky["text"].startswith("The mill fire of 1881")
    assert "…" in bsky["text"]
    assert {v["platform"] for v in compose_all(s)} == {
        "bluesky", "mastodon", "x", "threads", "facebook", "linkedin", "substack"}  # fmt: skip


def test_x_and_mastodon_count_links_as_short():
    long_link = "https://archivehub.example/h/" + "x" * 200 + "/"
    x = compose("x", src(link=long_link, body="Short words."))
    assert x["count"] < 100 and x["fits"]
    m = compose("mastodon", src(body="a " * 600), {"max_characters": 1000, "url_chars": 23})
    assert m["limit"] == 1000 and m["count"] <= 1000 and len(m["text"]) > 600


def test_notes_keep_their_lines_and_short_ones_are_untouched():
    note = compose("bluesky", src(kind="note", title="", body="Found it!\n\nThe 1881 census."))
    assert note["text"] == ("Found it!\n\nThe 1881 census.\n\n"
                            "https://archivehub.example/h/jane/the-mill-fire/")  # fmt: skip


def test_which_platforms_apply():
    names = lambda s: {v["platform"] for v in compose_all(s)}  # noqa: E731
    assert "instagram" in names(src(kind="photo", pictures=2))
    assert "instagram" not in names(src(kind="note", title=""))
    assert {"youtube", "tiktok"} <= names(src(kind="video"))
    assert "substack" not in names(src(kind="note", title=""))
    sub = compose("substack", src(html="<p>Hi</p>"))
    assert sub["html"].startswith("<p>Hi</p>") and "my homepage" in sub["html"]


def test_share_pages_carry_the_words():
    x = compose("x", src(body="Short."))
    q = parse_qs(urlsplit(x["share_url"]).query)
    assert q["text"][0] == x["text"]
    fb = compose("facebook", src(link=""))
    assert fb["share_url"] == "" and "only share a link" in fb["note"]


def test_bluesky_link_facets_count_bytes():
    text = "Café “mill” https://a.example/x."
    [f] = link_facets(text)
    start = len("Café “mill” ".encode())
    assert f["index"] == {"byteStart": start, "byteEnd": start + len(b"https://a.example/x")}
    assert f["features"][0]["uri"] == "https://a.example/x"


# --- Safety of outgoing requests -------------------------------------------------------


def test_only_public_https_servers(monkeypatch):
    assert net.clean_host("@jane@Mastodon.Social") == "mastodon.social"
    assert net.clean_host("https://mastodon.social/about") == "mastodon.social"
    with pytest.raises(net.ShareError):
        net.clean_host("localhost")
    monkeypatch.setattr(socket, "getaddrinfo",
                        lambda *a, **k: [(2, 1, 6, "", ("10.0.0.5", 443))])  # fmt: skip
    with pytest.raises(net.ShareError, match="isn't a public server"):
        net.check_host("sneaky.example")
    with pytest.raises(net.ShareError, match="https"):
        net.call("GET", "http://mastodon.social/api/v2/instance")


def test_connecting_is_off_without_a_key(settings, alice_client):
    settings.SOCIAL_TOKEN_KEY = ""
    settings.SOCIAL_TOKEN_KEY_FROM_SECRET = False
    assert alice_client.get("/api/v1/sharing/accounts").json()["enabled"] is False
    r = post(alice_client, "/api/v1/sharing/bluesky",
             {"handle": "jane.bsky.social", "app_password": APP_PASSWORD})  # fmt: skip
    assert r.status_code == 503


# --- Bluesky ---------------------------------------------------------------------------


def test_bluesky_needs_an_app_password_and_keeps_only_a_sealed_token(alice_client, fake):
    r = post(alice_client, "/api/v1/sharing/bluesky",
             {"handle": "jane.bsky.social", "app_password": "my-real-password"})  # fmt: skip
    assert r.status_code == 422 and "app password" in r.json()["detail"]
    assert fake.calls == []
    a = connect_bluesky(alice_client, fake)
    assert a["handle"] == "@jane.bsky.social" and a["platform"] == "bluesky"
    stored = SocialAccount.objects.get()
    assert stored.server == "pds.example.net"
    assert "refresh-1" not in stored.secret and vault.unseal(stored.secret) == "refresh-1"
    assert APP_PASSWORD not in json.dumps(list(SocialAccount.objects.values()), default=str)


def test_share_options_need_a_published_post(alice_client, home, fake):
    r = alice_client.post("/api/v1/home/posts", {"title": "Draft", "body": "Words."},
                          content_type=J)  # fmt: skip
    assert alice_client.get(f"/api/v1/home/posts/{r.json()['id']}/share").status_code == 409
    p = published(alice_client, title="The mill fire", body="It burned in 1881.")
    out = alice_client.get(f"/api/v1/home/posts/{p['id']}/share").json()
    assert out["link"].endswith("/h/janes-history/the-mill-fire/")
    assert {v["platform"] for v in out["versions"]} >= {"bluesky", "mastodon", "x"}
    assert out["connect_enabled"] and out["shares"] == []


def test_posting_to_bluesky_needs_confirmation_and_sends_a_link_card(alice_client, home, fake):
    a = connect_bluesky(alice_client, fake)
    p = published(alice_client, title="The mill fire", body="It burned in 1881.")
    url = f"/api/v1/home/posts/{p['id']}/share"
    text = "The mill fire\n\nhttp://testserver/h/janes-history/the-mill-fire/"
    r = post(alice_client, url, {"account_id": a["id"], "text": text})
    assert r.status_code == 400 and not fake.sent("createRecord")
    r = post(alice_client, url, {"account_id": a["id"], "text": text, "confirm": True})
    assert r.status_code == 201, r.content
    assert r.json()["url"] == "https://bsky.app/profile/did:plc:abc123/post/3kxyz"
    record = fake.sent("createRecord")[0]["json_body"]["record"]
    assert record["text"] == text and record["facets"][0]["features"][0]["uri"].endswith(
        "/the-mill-fire/")  # fmt: skip
    assert record["embed"]["$type"] == "app.bsky.embed.external"
    assert vault.unseal(SocialAccount.objects.get().secret) == "refresh-2"  # rotated
    again = post(alice_client, url, {"account_id": a["id"], "text": text, "confirm": True})
    assert again.status_code == 409 and "already posted" in again.json()["detail"]
    third = post(alice_client, url, {"account_id": a["id"], "text": text, "confirm": True,
                                     "again": True})  # fmt: skip
    assert third.status_code == 201 and Share.objects.filter(status="sent").count() == 2


def test_too_long_or_expired_sign_in_posts_nothing(alice_client, home, fake):
    a = connect_bluesky(alice_client, fake)
    p = published(alice_client, title="Mill", body="Words.")
    url = f"/api/v1/home/posts/{p['id']}/share"
    r = post(alice_client, url, {"account_id": a["id"], "text": "x" * 301, "confirm": True})
    assert r.status_code == 422 and "300" in r.json()["detail"]
    fake.on("POST", "https://pds.example.net/xrpc/com.atproto.server.refreshSession",
            (400, {"error": "ExpiredToken"}))  # fmt: skip
    r = post(alice_client, url, {"account_id": a["id"], "text": "Mill", "confirm": True})
    assert r.status_code == 409 and "Connect the account again" in r.json()["detail"]
    assert not fake.sent("createRecord")
    assert SocialAccount.objects.get().needs_reconnect
    assert Share.objects.get().status == "failed"


def test_pictures_go_without_location_data_and_permission_is_asked(alice_client, home, project,
                                                                   fake):  # fmt: skip
    a = connect_bluesky(alice_client, fake)
    f = picture(alice_client, project)
    r = alice_client.post("/api/v1/home/posts", {"kind": "photo", "title": "The mill"},
                          content_type=J)  # fmt: skip
    pid = r.json()["id"]
    post(alice_client, f"/api/v1/home/posts/{pid}/images",
         {"file_id": str(f.id), "rights": "permission", "credit": "Berkshire Record Office",
          "caption": "The mill in 1900"})  # fmt: skip
    r = post(alice_client, f"/api/v1/home/posts/{pid}/publish", {"confirm_warnings": True})
    assert r.status_code == 200, r.content
    url = f"/api/v1/home/posts/{pid}/share"
    # The picture is private in the Archive: that warning is confirmed again for each share.
    body = {"account_id": a["id"], "text": "The mill", "confirm": True, "confirm_warnings": True}
    r = post(alice_client, url, body)
    assert r.status_code == 409 and "permission" in r.json()["detail"]
    r = post(alice_client, url, {**body, "pictures_allowed": True})
    assert r.status_code == 201, r.content
    [upload] = fake.sent("uploadBlob")
    with Image.open(io.BytesIO(upload["data"])) as img:
        assert not img.getexif() and img.width == 900
    assert len(upload["data"]) <= 950_000
    record = fake.sent("createRecord")[0]["json_body"]["record"]
    assert record["embed"]["images"][0]["alt"] == "The mill in 1900"
    assert record["embed"]["images"][0]["aspectRatio"] == {"width": 900, "height": 600}
    PostImage.objects.update(rights="own")
    r = post(alice_client, url, {**body, "with_pictures": False, "again": True})
    assert r.status_code == 201 and r.json()["pictures"] == 0


def test_living_people_need_confirming_again(alice_client, home, project, fake):
    a = connect_bluesky(alice_client, fake)
    Person.objects.create(project=project, name="Mary Smith", living_status=LivingStatus.UNKNOWN)
    p = published(alice_client, title="Mary Smith's mill", body="Words.")
    url = f"/api/v1/home/posts/{p['id']}/share"
    body = {"account_id": a["id"], "text": "Mary Smith's mill", "confirm": True}
    r = post(alice_client, url, body)
    assert r.status_code == 409 and "may be living" in r.json()["detail"]
    assert post(alice_client, url, {**body, "confirm_warnings": True}).status_code == 201


def test_other_peoples_posts_and_accounts_are_out_of_reach(alice_client, bob_client, home, fake):
    a = connect_bluesky(alice_client, fake)
    p = published(alice_client, title="Mill", body="Words.")
    assert bob_client.get(f"/api/v1/home/posts/{p['id']}/share").status_code == 404
    r = post(bob_client, f"/api/v1/home/posts/{p['id']}/share",
             {"account_id": a["id"], "text": "x", "confirm": True})  # fmt: skip
    assert r.status_code == 404
    assert bob_client.delete(f"/api/v1/sharing/accounts/{a['id']}").status_code == 404


# --- Mastodon --------------------------------------------------------------------------


def mastodon_routes(fake):
    s = "https://toot.example"
    fake.on("POST", f"{s}/api/v1/apps", (200, {"client_id": "cid", "client_secret": "csecret"}))
    fake.on("POST", f"{s}/oauth/token", (200, {"access_token": "tok", "token_type": "Bearer"}))
    fake.on("GET", f"{s}/api/v1/accounts/verify_credentials",
            (200, {"id": "42", "username": "jane", "acct": "jane",
                   "url": "https://toot.example/@jane"}))  # fmt: skip
    fake.on("GET", f"{s}/api/v2/instance", (200, {"configuration": {"statuses": {
        "max_characters": 1000, "characters_reserved_per_url": 23,
        "max_media_attachments": 4}}}))  # fmt: skip
    fake.on("POST", f"{s}/api/v2/media", (202, {"id": "m1", "url": None}))
    fake.on("GET", f"{s}/api/v1/media/m1", (200, {"id": "m1", "url": "https://x"}))
    fake.on("POST", f"{s}/api/v1/statuses",
            (200, {"id": "9", "url": "https://toot.example/@jane/9"}))  # fmt: skip
    fake.on("POST", f"{s}/oauth/revoke", (200, {}))


def connect_mastodon(client, fake):
    mastodon_routes(fake)
    r = post(client, "/api/v1/sharing/mastodon", {"server": "@jane@toot.example"})
    assert r.status_code == 200, r.content
    q = parse_qs(urlsplit(r.json()["url"]).query)
    assert r.json()["url"].startswith("https://toot.example/oauth/authorize?")
    assert q["code_challenge_method"] == ["S256"] and q["scope"][0].startswith("read:accounts")
    return q["state"][0]


def test_mastodon_sign_in_checks_state_and_reads_the_servers_limits(alice_client, fake):
    state = connect_mastodon(alice_client, fake)
    r = alice_client.get("/api/v1/sharing/mastodon/callback?code=abc&state=wrong")
    assert r.status_code == 302 and "error=" in r["Location"]
    assert SocialAccount.objects.count() == 0
    state = connect_mastodon(alice_client, fake)
    r = alice_client.get(f"/api/v1/sharing/mastodon/callback?code=abc&state={state}")
    assert r.status_code == 302 and "connected=" in r["Location"], r["Location"]
    a = SocialAccount.objects.get()
    assert a.handle == "@jane@toot.example" and a.limits["max_characters"] == 1000
    assert vault.unseal(a.secret) == "tok" and "tok" not in a.secret
    token = fake.sent("/oauth/token")[-1]["form"]
    assert token["code_verifier"] and token["grant_type"] == "authorization_code"


def test_posting_to_mastodon_with_a_picture(alice_client, home, project, fake):
    state = connect_mastodon(alice_client, fake)
    alice_client.get(f"/api/v1/sharing/mastodon/callback?code=abc&state={state}")
    a = SocialAccount.objects.get()
    f = picture(alice_client, project)
    r = alice_client.post("/api/v1/home/posts", {"kind": "photo", "title": "The mill"},
                          content_type=J)  # fmt: skip
    pid = r.json()["id"]
    post(alice_client, f"/api/v1/home/posts/{pid}/images",
         {"file_id": str(f.id), "rights": "own", "caption": "Mill"})  # fmt: skip
    post(alice_client, f"/api/v1/home/posts/{pid}/publish", {"confirm_warnings": True})
    r = post(alice_client, f"/api/v1/home/posts/{pid}/share",
             {"account_id": str(a.id), "text": "The mill", "confirm": True,
              "confirm_warnings": True})  # fmt: skip
    assert r.status_code == 201, r.content
    assert r.json()["url"] == "https://toot.example/@jane/9"
    [status] = fake.sent("/api/v1/statuses")
    assert status["json_body"] == {"status": "The mill", "media_ids": ["m1"],
                                   "visibility": "public"}  # fmt: skip
    assert status["headers"]["Idempotency-Key"] == r.json()["id"]
    assert status["headers"]["Authorization"] == "Bearer tok"
    assert fake.sent("/api/v1/media/m1")  # waited for processing
    assert alice_client.delete(f"/api/v1/sharing/accounts/{a.id}").status_code == 204
    assert fake.sent("/oauth/revoke")[0]["form"]["token"] == "tok"
    assert SocialAccount.objects.count() == 0
    assert Share.objects.get().account is None  # the record of what was posted stays


# --- Into a community ------------------------------------------------------------------


def test_sharing_to_a_community_makes_a_link_post(alice_client, home, settings):
    settings.ALLOWED_HOSTS = ["testserver", "archivehub.example"]
    p = published(alice_client, title="The mill fire", summary="It burned in 1881.",
                  body="Words.")  # fmt: skip
    url = f"/api/v1/home/posts/{p['id']}/share/community"
    body = json.dumps({"community": "local-areas"})
    r = alice_client.post(url, body, J, HTTP_HOST="archivehub.example")
    assert r.status_code == 403  # forum rules not accepted yet
    post(alice_client, "/api/v1/forums/rules", {"public_name": "Jane", "accept": True})
    r = alice_client.post(url, body, J, HTTP_HOST="archivehub.example")
    assert r.status_code == 201, r.content
    t = Thread.objects.get(pk=r.json()["id"])
    assert t.kind == "link" and t.link_url.endswith("/h/janes-history/the-mill-fire/")
    assert t.title == "The mill fire" and t.posts.first().body == "It burned in 1881."


# --- Chat ------------------------------------------------------------------------------


def test_chat_writes_versions_but_cannot_post(alice, alice_client, home, fake, settings):
    from assistant.tools import ToolKit

    settings.SITE_URL = "https://archivehub.example"
    kit = ToolKit(user=alice)
    out, error = kit.run("prepare_share", {})
    assert not error and '"ready": false' in out
    p = published(alice_client, title="The mill fire", body="It burned in 1881.")
    out, error = kit.run("prepare_share", {"platforms": ["bluesky", "x"]})
    data = json.loads(out)
    assert data["ready"] and data["share_page"] == f"/homepage/posts/{p['id']}/share"
    assert [v["name"] for v in data["versions"]] == ["Bluesky", "X"]
    assert (
        "https://archivehub.example/h/janes-history/the-mill-fire/" in data["versions"][0]["text"]
    )
    assert fake.calls == [] and Share.objects.count() == 0
