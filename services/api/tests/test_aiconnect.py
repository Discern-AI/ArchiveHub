"""A person's own AI tool reading one project, read-only (WP16 stage 7, ADR-063).
All people are fictional."""

import json

import pytest
from django.contrib.contenttypes.models import ContentType
from django.test import Client

from aiconnect.models import ConnectionKey, hash_key
from archive.models import Derivative, FileAsset
from genealogy.models import RelationKind, Relationship
from history.models import Assertion, LivingStatus, Person
from projects.models import Project, ProjectMember, Role

pytestmark = pytest.mark.django_db
JSON = "application/json"
URL = "/api/v1/mcp"


@pytest.fixture
def family(alice):
    project = Project.objects.create(owner=alice, title="Synthetic family")
    p = {}
    for name, living in [("Walter Example", False), ("Ann Example", False),
                         ("Kate Example", True), ("Joe Example", False)]:  # fmt: skip
        p[name.split()[0]] = Person.objects.create(
            project=project, name=name,
            living_status=LivingStatus.LIVING if living else LivingStatus.DECEASED,
        )  # fmt: skip
    for a, b in [("Walter", "Ann"), ("Ann", "Kate"), ("Kate", "Joe")]:
        Relationship.objects.create(project=project, person=p[a], relative=p[b],
                                    kind=RelationKind.PARENT)  # fmt: skip
    Assertion.objects.create(
        subject_type=ContentType.objects.get_for_model(Person), subject_id=p["Walter"].id,
        predicate="birth date", value="1851", project=project,
    )  # fmt: skip
    f = FileAsset.objects.create(project=project, name="letter.txt", original="x/letter.txt",
                                 size=10, sha256="0" * 64)  # fmt: skip
    Derivative.objects.create(file=f, kind="text", method="extracted",
                              text="Dear Walter, the carter came by the mill on Tuesday.")  # fmt: skip
    other = Project.objects.create(owner=alice, title="Another project")
    Person.objects.create(project=other, name="Elsewhere Example",
                          living_status=LivingStatus.DECEASED)  # fmt: skip
    return project, p


def make_key(client, project, name="My Claude"):
    r = client.post(f"/api/v1/projects/{project.id}/connection-keys", {"name": name},
                    content_type=JSON)  # fmt: skip
    assert r.status_code == 201, r.content
    return r.json()


def rpc(key, method, params=None, id_=1, **headers):
    c = Client()
    body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
    if id_ is not None:
        body["id"] = id_
    return c.post(URL, json.dumps(body), content_type=JSON,
                  HTTP_AUTHORIZATION=f"Bearer {key}" if key else "", **headers)  # fmt: skip


def call(key, tool, **arguments):
    r = rpc(key, "tools/call", {"name": tool, "arguments": arguments}).json()["result"]
    return json.loads(r["content"][0]["text"]), r["isError"]


def test_keys_are_shown_once_and_stored_hashed(family, alice_client):
    project, _ = family
    made = make_key(alice_client, project)
    assert made["key"].startswith("ahk_") and made["endpoint"].endswith("/api/v1/mcp")
    k = ConnectionKey.objects.get()
    assert k.key_hash == hash_key(made["key"]) and made["key"] not in k.key_hash
    listed = alice_client.get(f"/api/v1/projects/{project.id}/connection-keys").json()
    assert "key" not in listed["keys"][0] and listed["keys"][0]["made_by"] == "You"
    assert listed["can_make"]


def test_handshake_and_tools_are_read_only(family, alice_client):
    project, _ = family
    key = make_key(alice_client, project)["key"]
    init = rpc(key, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                   "clientInfo": {"name": "test", "version": "1"}}).json()  # fmt: skip
    assert init["result"]["protocolVersion"] == "2025-06-18"
    assert "Synthetic family" in init["result"]["instructions"]
    assert rpc(key, "notifications/initialized", id_=None).status_code == 202
    names = {t["name"] for t in rpc(key, "tools/list").json()["result"]["tools"]}
    assert {"find_people", "get_person", "how_related", "search_files", "place_then"} <= names
    assert not names & {"search_connector", "change_homepage", "prepare_share", "draft_post",
                        "research_log_add", "draft_letter"}  # fmt: skip
    tools = rpc(key, "tools/list").json()["result"]["tools"]
    assert all(t["annotations"]["readOnlyHint"] for t in tools)
    assert rpc(key, "resources/list").json()["error"]["code"] == -32601


def test_reads_one_project_and_never_living_people(family, alice_client):
    project, p = family
    key = make_key(alice_client, project)["key"]
    people, _ = call(key, "find_people")
    names = [x["name"] for x in people["people"]]
    assert names == ["Ann Example", "Joe Example", "Walter Example"]  # not Kate, not Elsewhere
    about, _ = call(key, "about_project")
    assert about["people_hidden"] == 1 and about["people_who_died"] == 3
    walter, _ = call(key, "get_person", person="Walter Example")
    assert walter["facts"][0]["value"] == "1851" and walter["children"] == ["Ann Example"]
    ann, _ = call(key, "get_person", person=str(p["Ann"].id))
    assert ann["children"] == ["a living relative"]
    hidden, err = call(key, "get_person", person="Kate Example")
    assert err and "never shared" in hidden["error"]
    elsewhere, err = call(key, "get_person", person="Elsewhere Example")
    assert err
    related, _ = call(key, "how_related", person_a="Walter Example", person_b="Joe Example")
    assert related["ways"][0]["line"] == [
        "Walter Example",
        "Ann Example",
        "a living relative",
        "Joe Example",
    ]
    found, _ = call(key, "search_files", query="carter mill")
    assert found["results"][0]["file"] == "letter.txt"
    shared, err = call(key, "place_then", place="Lemberg", year=1890)
    assert not err and shared["today"] == "Ukraine"
    bad, err = call(key, "change_homepage", text="x")
    assert err and "Unknown tool" in bad["error"]


def test_no_key_no_cookies_and_turned_off_keys(family, alice_client, alice):
    project, _ = family
    made = make_key(alice_client, project)
    assert rpc("", "tools/list").status_code == 401
    assert rpc("ahk_wrong", "tools/list").status_code == 401
    # A signed-in browser session alone isn't enough.
    r = alice_client.post(URL, json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}),
                          content_type=JSON)  # fmt: skip
    assert r.status_code == 401 and r["WWW-Authenticate"].startswith("Bearer")
    other_site = rpc(made["key"], "tools/list", HTTP_ORIGIN="https://evil.example")
    assert other_site.status_code == 403
    assert Client().get(URL).status_code == 405
    assert alice_client.delete(f"/api/v1/connection-keys/{made['id']}").status_code == 204
    assert rpc(made["key"], "tools/list").status_code == 401


def test_who_can_make_and_see_keys(family, alice_client, bob, bob_client):
    project, _ = family
    assert bob_client.post(f"/api/v1/projects/{project.id}/connection-keys", {"name": "x"},
                           content_type=JSON).status_code == 404  # fmt: skip
    member = ProjectMember.objects.create(project=project, user=bob, role=Role.VIEWER)
    assert not bob_client.get(f"/api/v1/projects/{project.id}/connection-keys").json()["can_make"]
    assert bob_client.post(f"/api/v1/projects/{project.id}/connection-keys", {"name": "x"},
                           content_type=JSON).status_code == 404  # fmt: skip
    member.role = Role.EDITOR
    member.save()
    bobs = make_key(bob_client, project, "Bob's tool")
    alices = make_key(alice_client, project)
    seen_by_bob = bob_client.get(f"/api/v1/projects/{project.id}/connection-keys").json()
    assert [k["name"] for k in seen_by_bob["keys"]] == ["Bob's tool"]
    seen_by_owner = alice_client.get(f"/api/v1/projects/{project.id}/connection-keys").json()
    assert {k["made_by"] for k in seen_by_owner["keys"]} == {"You", "A project member"}
    assert bob_client.delete(f"/api/v1/connection-keys/{alices['id']}").status_code == 404
    # When Bob leaves the project, his key stops working.
    assert rpc(bobs["key"], "tools/list").status_code == 200
    member.delete()
    assert rpc(bobs["key"], "tools/list").status_code == 401
    # The owner can turn off anyone's key on their project.
    assert alice_client.delete(f"/api/v1/connection-keys/{bobs['id']}").status_code == 204
