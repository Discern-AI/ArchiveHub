"""The Home page: homepages people can browse, and the forum groups (16 Dec 2026)."""

import pytest
from django.utils import timezone

from community.models import Category
from publishing.models import Homepage, PageStatus, Post

pytestmark = pytest.mark.django_db
JSON = "application/json"


def home(owner, slug, live=True, listed=True, tagline=""):
    return Homepage.objects.create(owner=owner, slug=slug, title=slug.replace("-", " ").title(),
                                   tagline=tagline, live=live, listed=listed)  # fmt: skip


def test_lists_only_homepages_that_are_on_and_listed(alice, bob, alice_client):
    from conftest import make_user

    pubs = home(bob, "pub-history", tagline="Inns of a market town")
    Post.objects.create(homepage=pubs, title="The Bell", slug="the-bell", body="x",
                        status=PageStatus.PUBLISHED, published_at=timezone.now())  # fmt: skip
    Post.objects.create(homepage=pubs, title="Draft", slug="draft", body="x")
    home(alice, "alice-notes")
    home(make_user("carol@example.com"), "switched-off", live=False)
    home(make_user("dan@example.com"), "unlisted", listed=False)

    rows = alice_client.get("/api/v1/homepages").json()
    assert [r["slug"] for r in rows] == ["pub-history", "alice-notes"]
    first = rows[0]
    assert first == {**first, "title": "Pub History", "url": "/h/pub-history/", "posts": 1,
                     "mine": False}  # fmt: skip
    assert rows[1]["mine"] is True
    found = alice_client.get("/api/v1/homepages", {"q": "market inns"}).json()
    assert [r["slug"] for r in found] == ["pub-history"]
    assert alice_client.get("/api/v1/homepages", {"q": "nothing here"}).json() == []


def test_listing_is_a_setting_you_can_turn_off(alice_client):
    body = {"slug": "my-page", "title": "My page", "live": True}
    assert alice_client.put("/api/v1/home", body, content_type=JSON).json()["listed"] is True
    r = alice_client.put("/api/v1/home", {**body, "listed": False}, content_type=JSON)
    assert r.json()["listed"] is False
    assert alice_client.get("/api/v1/homepages").json() == []


def test_needs_signing_in(client):
    assert client.get("/api/v1/homepages").status_code == 401


def test_ten_starting_forum_groups_including_casual():
    slugs = set(Category.objects.values_list("slug", flat=True))
    assert {"casual", "genealogy", "pubs-and-breweries", "maps-and-old-places"} <= slugs
    assert len(slugs) >= 10
