"""The research log and evidence rules (WP16 stage 3, ADR-059). Synthetic data only."""

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.files.uploadedfile import SimpleUploadedFile

from archive.models import FileAsset
from assistant.tools import ToolKit
from explorer.models import BasketItem
from genealogy.evidence import independent, strength, suggest
from genealogy.models import ResearchLogEntry
from history.models import Assertion, AssertionEvidence, Person
from projects.models import Project, ProjectMember, Role
from tests.test_genealogy import GED, JSON
from tests.test_world_sources import OA_DOC, _fake

pytestmark = pytest.mark.django_db


@pytest.fixture
def project(alice):
    return Project.objects.create(owner=alice, title="Sample family")


@pytest.fixture
def imported(alice_client, project):
    r = alice_client.post(
        f"/api/v1/projects/{project.id}/files",
        {"file": SimpleUploadedFile("sample_family.ged", GED)},
    )
    f = FileAsset.objects.get(pk=r.json()["id"])
    job = alice_client.post(
        f"/api/v1/files/{f.id}/jobs", {"kind": "gedcom_import"}, content_type=JSON
    ).json()
    assert job["status"] == "done", job
    return f, job


def log(client, project, **fields):
    body = {
        "where": "FreeBMD",
        "searched_for": "Arthur Sample, birth",
        "method": "Surname Sample and Sampel, births 1919–1923, all districts",
        "result": "nothing",
    } | fields
    return client.post(f"/api/v1/projects/{project.id}/research-log", body, content_type=JSON)


# --- The research log --------------------------------------------------------------


def test_log_keeps_searches_including_nothing_found(imported, alice_client, project):
    arthur = Person.objects.get(project=project, name="Arthur Sample")
    r = log(alice_client, project, person_id=str(arthur.id))
    assert r.status_code == 201
    entry = r.json()
    assert entry["result_label"] == "Nothing found" and entry["by_assistant"] is False
    assert log(alice_client, project, result="found", found=2, method="").status_code == 201

    every = alice_client.get(f"/api/v1/projects/{project.id}/research-log").json()
    assert len(every) == 2
    his = alice_client.get(
        f"/api/v1/projects/{project.id}/research-log?person_id={arthur.id}"
    ).json()
    assert [e["id"] for e in his] == [entry["id"]]


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"method": "looked"}, "Say how you searched"),
        ({"where": " "}, "Say where you searched"),
        ({"searched_on": "2999-01-01"}, "future"),
        ({"url": "javascript:alert(1)"}, "https://"),
    ],
)
def test_log_refuses_unclear_entries(alice_client, project, fields, message):
    r = log(alice_client, project, **fields)
    assert r.status_code == 422 and message in r.json()["detail"]


def test_log_is_private_and_viewers_only_read(alice_client, bob, bob_client, project):
    entry = log(alice_client, project).json()
    url = f"/api/v1/projects/{project.id}/research-log"
    assert bob_client.get(url).status_code == 404
    ProjectMember.objects.create(project=project, user=bob, role=Role.VIEWER)
    assert len(bob_client.get(url).json()) == 1
    assert log(bob_client, project).status_code == 404
    assert bob_client.delete(f"{url}/{entry['id']}").status_code == 404
    assert alice_client.delete(f"{url}/{entry['id']}").status_code == 204
    assert ResearchLogEntry.objects.count() == 0


def test_assistant_searches_are_logged_and_readable(monkeypatch, alice, project):
    _fake(monkeypatch, {"response": {"number_found": 1, "docs": [OA_DOC]}})
    kit = ToolKit(user=alice, project_id=project.id)
    kit.run("search_connector", {"source": "open-archives", "query": "Jansen"})
    _fake(monkeypatch, {"response": {"number_found": 0, "docs": []}})
    kit.run("search_connector", {"source": "open-archives", "query": "Voorbeeldt"})
    entries = list(ResearchLogEntry.objects.order_by("created_at"))
    assert [e.result for e in entries] == ["found", "nothing"]
    assert all(e.by_assistant and e.source_key == "open-archives" for e in entries)
    assert "“Voorbeeldt”" in entries[1].method  # nothing found, with how it was searched

    content, is_error = kit.run("research_log", {})
    assert not is_error and "Nothing found" in content and "Voorbeeldt" in content
    # No project, or someone else's: nothing logged and nothing read.
    ToolKit(user=alice).run("search_connector", {"source": "open-archives", "query": "X"})
    assert ResearchLogEntry.objects.count() == 2
    other = Project.objects.create(owner=alice, title="Other")
    content, _ = ToolKit(user=alice, project_id=other.id).run("research_log", {})
    assert "Voorbeeldt" not in content


def test_assistant_cannot_read_a_log_it_cannot_see(alice_client, bob, project):
    log(alice_client, project)
    content, _ = ToolKit(user=bob, project_id=project.id).run("research_log", {})
    assert "FreeBMD" not in content and "isn't in a project" in content


# --- Independent sources and claim strength -----------------------------------------


def _claim(project, person, value, predicate="birth date"):
    return Assertion.objects.create(
        subject_type=ContentType.objects.get_for_model(Person), subject_id=person.id,
        predicate=predicate, value=value, project=project,
    )  # fmt: skip


def _saved(project, n):
    return BasketItem.objects.create(
        project=project, connector="x", external_id=str(n), title=f"Find {n}",
        storage="reference_only",
    )  # fmt: skip


def _ev(claim, item, stance="supports"):
    return AssertionEvidence.objects.create(assertion=claim, basket_item=item, stance=stance)


def test_strength_counts_copies_once(project):
    person = Person.objects.create(project=project, name="Walter Sample")
    claim = _claim(project, person, "1890")
    assert strength(claim)["level"] == "none"
    index = _ev(claim, _saved(project, 1))
    assert strength(claim)["level"] == "single"
    image = _ev(claim, _saved(project, 2))
    assert strength(claim)["level"] == "corroborated"
    # The image is of the same register entry as the index: one source.
    import uuid

    group = uuid.uuid4()
    for e in (index, image):
        e.copy_group = group
        e.save()
    s = strength(claim)
    assert s["level"] == "single" and s["independent"] == 1 and "2 copies" in s["why"]
    assert independent([index, image]) == 1


def test_strength_shows_contradictions(project):
    person = Person.objects.create(project=project, name="Walter Sample")
    a = _claim(project, person, "1890")
    b = _claim(project, person, "1891")
    _ev(a, _saved(project, 1))
    _ev(a, _saved(project, 2))
    assert strength(a, [b])["level"] == "corroborated"  # the rival has no source
    _ev(b, _saved(project, 3))
    s = strength(a, [b])
    assert s["level"] == "contradicted" and "2 independent sources back this one" in s["why"]
    _ev(a, _saved(project, 4), stance="disputes")
    assert strength(a)["disputing"] == 1


def test_person_page_shows_strength_and_marks_copies(imported, alice_client, project):
    arthur = Person.objects.get(project=project, name="Arthur Sample")
    claim = _claim(project, arthur, "Licensed victualler", "occupation")
    one, two = _ev(claim, _saved(project, 1)), _ev(claim, _saved(project, 2))

    def answer_for():
        page = alice_client.get(f"/api/v1/projects/{project.id}/people/{arthur.id}").json()
        fact = next(f for f in page["facts"] if f["question"] == "occupation")
        return next(a for a in fact["answers"] if a["id"] == str(claim.id))

    answer = answer_for()
    # The imported "Publican" differs, but the tree file isn't a source, so no conflict.
    assert answer["strength"]["level"] == "corroborated"
    assert answer["strength"]["independent"] == 2
    page = alice_client.get(f"/api/v1/projects/{project.id}/people/{arthur.id}").json()
    fact = next(f for f in page["facts"] if f["question"] == "occupation")
    imported_answer = next(a for a in fact["answers"] if a["value"] == "Publican")
    assert imported_answer["strength"]["level"] == "contradicted"
    born = next(f for f in page["facts"] if f["question"] == "birth date")["answers"][0]
    assert born["strength"]["level"] == "none"
    assert "imported family tree" in born["strength"]["why"]
    assert {e["id"] for e in answer["evidence"]} == {str(one.id), str(two.id)}

    url = f"/api/v1/projects/{project.id}/evidence/{two.id}"
    r = alice_client.patch(url, {"copy_of": str(one.id)}, content_type=JSON)
    assert r.status_code == 200
    answer = answer_for()
    assert answer["strength"]["independent"] == 1
    assert len({e["copy_group"] for e in answer["evidence"]}) == 1
    # Undo, and the two count separately again.
    alice_client.patch(url, {"copy_of": None}, content_type=JSON)
    assert strength(claim)["level"] == "corroborated"
    # Not itself, not across facts, not for viewers or other projects.
    assert alice_client.patch(url, {"copy_of": str(two.id)}, content_type=JSON).status_code == 422
    elsewhere = _ev(_claim(project, arthur, "1921"), _saved(project, 3))
    r = alice_client.patch(url, {"copy_of": str(elsewhere.id)}, content_type=JSON)
    assert r.status_code == 404


# --- Two facts besides the name -----------------------------------------------------


def test_linking_a_record_needs_two_agreeing_facts(imported, alice_client, project):
    arthur = Person.objects.get(project=project, name="Arthur Sample")
    claim = Assertion.objects.filter(subject_id=arthur.id, predicate="occupation").first()
    item = _saved(project, 1)
    add = f"/api/v1/projects/{project.id}/claims/{claim.id}/evidence"
    r = alice_client.post(add, {"basket_item_id": str(item.id)}, content_type=JSON)
    assert r.status_code == 422 and "two facts besides the name" in r.json()["detail"]
    one = {"basket_item_id": str(item.id), "agreeing": ["occupation", "made-up fact"]}
    assert alice_client.post(add, one, content_type=JSON).status_code == 422
    # A mention needs no match.
    mention = {"basket_item_id": str(item.id), "stance": "mentions"}
    assert alice_client.post(add, mention, content_type=JSON).status_code == 201
    two = {"basket_item_id": str(_saved(project, 2).id), "agreeing": ["occupation", "birthplace"]}
    assert alice_client.post(add, two, content_type=JSON).status_code == 201
    saved = AssertionEvidence.objects.get(basket_item__external_id="2")
    assert saved.agreeing == ["birthplace", "occupation"]


def test_match_suggestions_come_from_the_record_words(imported, alice_client, project):
    arthur = Person.objects.get(project=project, name="Arthur Sample")
    item = BasketItem.objects.create(
        project=project, connector="x", external_id="m",
        title="1939 Register: Arthur Sample, publican, born 1921, Newbury; wife Edith Sample",
        storage="reference_only",
    )  # fmt: skip
    r = alice_client.get(
        f"/api/v1/projects/{project.id}/people/{arthur.id}/match?basket_item_id={item.id}"
    ).json()
    assert r["needed"] == 2 and "father's name" in r["facts"]
    assert set(r["suggested"]) >= {"birth year or age", "birthplace", "occupation"}
    # Names of relatives need the given name and surname; ages work out a birth year.
    facts = {"birth date": "ABT 1921"}
    assert suggest(facts, {"spouse": ["Edith Fictional"]}, "Edith Sample, aged 18 in 1939") == [
        "birth year or age"
    ]
    assert suggest({}, {"father": ["Walter Sample"]}, "son of Walter Sample") == ["father's name"]
    assert suggest({}, {"father": ["Walter Sample"]}, "son of Walter Jones") == []
