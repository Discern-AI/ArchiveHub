import json
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from archive.models import FileAsset
from assistant.tools import ToolKit
from genealogy.gedcom import parse, parse_date
from genealogy.models import Relationship
from history.models import Assertion, Person
from projects.models import Project

pytestmark = pytest.mark.django_db
GED = (Path(__file__).parents[3] / "fixtures" / "illustrative" / "sample_family.ged").read_bytes()
JSON = "application/json"


@pytest.fixture
def project(alice):
    return Project.objects.create(owner=alice, title="Sample family")


@pytest.fixture
def imported(alice_client, project):
    r = alice_client.post(
        f"/api/v1/projects/{project.id}/files",
        {"file": SimpleUploadedFile("sample_family.ged", GED)},
    )
    assert r.status_code == 201, r.content
    f = FileAsset.objects.get()
    assert f.status == "needs_processing"
    job = alice_client.post(
        f"/api/v1/files/{f.id}/jobs", {"kind": "gedcom_import"}, content_type=JSON
    ).json()
    assert job["status"] == "done", job
    return f, job


def test_dates_keep_original_wording():
    assert vars(parse_date("ABT 1921")) == {
        "text": "ABT 1921",
        "year_from": 1921,
        "year_to": 1921,
        "precision": "approximate",
    }
    assert parse_date("BET 1990 AND 1992").precision == "range"
    assert parse_date("BEF 1953").year_to == 1953 and parse_date("BEF 1953").year_from is None
    assert parse_date("14 MAR 1988").precision == "exact"
    assert parse_date("unknown").precision == "unknown"


def test_parser_joins_continuations():
    (head, person) = parse("0 HEAD\n0 @I1@ INDI\n1 NOTE A keen\n2 CONC  cyclist.\n")
    assert person.first("NOTE").value == "A keen cyclist."


def test_import_creates_people_relationships_and_claims(imported, project):
    f, job = imported
    report = job["result"].pop("report")
    r = job["result"]
    assert (r["people"], r["families"], r["living_private"]) == (5, 2, 2)
    assert (r["mode"], r["added"], r["updated"]) == ("new", 5, 0) and r["change_set"]
    # Checked after every import: the only finding is that the dates have no source yet.
    assert r["health"]["by_kind"] == {"sources": 1}
    assert report["gedcom_version"] == "5.5.1" and report["made_by"] == "ArchiveHubTestData"
    assert report["notes_not_imported"] == 1  # Tom's "keen cyclist" note
    assert report["source_citations_not_imported"] == 0 and report["media_references"] == 0
    arthur = Person.objects.get(project=project, external_id="@I1@")
    assert arthur.name == "Arthur Sample" and arthur.living_status == "deceased"
    # No death recorded and born within 110 years: treated as living, so private.
    alice_s = Person.objects.get(project=project, external_id="@I3@")
    assert alice_s.living_status == "living"
    walter = Person.objects.get(project=project, external_id="@I5@")
    assert walter.living_status == "deceased"  # born 1890: presumed dead
    birth = Assertion.objects.get(subject_id=arthur.id, predicate="birth date")
    assert (birth.date_text, birth.date_precision, birth.method) == (
        "ABT 1921",
        "approximate",
        "import",
    )
    ev = birth.evidence.get()
    assert ev.file_id == f.id and ev.location == "GEDCOM @I1@" and ev.record is None
    assert Relationship.objects.filter(project=project, kind="parent").count() == 5
    assert Relationship.objects.filter(project=project, kind="spouse").count() == 1


def test_reimport_does_not_duplicate(imported, alice_client, project):
    f, _ = imported
    before = (Person.objects.count(), Assertion.objects.count(), Relationship.objects.count())
    alice_client.post(f"/api/v1/files/{f.id}/jobs", {"kind": "gedcom_import"}, content_type=JSON)
    assert (
        Person.objects.count(),
        Assertion.objects.count(),
        Relationship.objects.count(),
    ) == before


def test_person_page_correction_and_export(imported, alice_client, project):
    arthur = Person.objects.get(project=project, external_id="@I1@")
    base = f"/api/v1/projects/{project.id}/people"
    detail = alice_client.get(f"{base}/{arthur.id}").json()
    assert [p["name"] for p in detail["parents"]] == ["Walter Sample"]
    assert sorted(p["name"] for p in detail["children"]) == ["Alice Sample", "Tom Sample"]
    assert [p["name"] for p in detail["partners"]] == ["Edith Fictional"]

    # Correct the birth date from memory: the imported claim stays beside it.
    r = alice_client.post(f"{base}/{arthur.id}/claims",
                          {"predicate": "birth date", "value": "1922", "status": "remembered",
                           "note": "Mum always said 1922"}, content_type=JSON)  # fmt: skip
    assert r.status_code == 201
    facts = {f["question"]: f for f in alice_client.get(f"{base}/{arthur.id}").json()["facts"]}
    birth = facts["birth date"]
    assert birth["disputed"] is True
    assert {(a["value"], a["method"], a["in_use"]) for a in birth["answers"]} == {
        ("ABT 1921", "import", False),
        ("1922", "user", True),
    }

    export = alice_client.get(f"/api/v1/projects/{project.id}/gedcom")
    text = export.content.decode()
    assert export["Content-Disposition"].startswith("attachment")
    assert "1 NAME Arthur /Sample/" in text and "2 DATE 1922" in text
    assert "Living person: keep private." in text
    assert text.startswith("0 HEAD") and text.rstrip().endswith("0 TRLR")
    # The export reads back in.
    people = [r for r in parse(text) if r.tag == "INDI"]
    assert len(people) == 5


def test_family_is_private(imported, project, bob_client, bob):
    arthur = Person.objects.get(project=project, external_id="@I1@")
    assert bob_client.get(f"/api/v1/projects/{project.id}/people").status_code == 404
    assert bob_client.get(f"/api/v1/projects/{project.id}/gedcom").status_code == 404
    assert bob_client.get(f"/api/v1/evidence/person/{arthur.id}?predicate=name").status_code == 404
    # The assistant can't find another user's relatives either.
    result = json.loads(ToolKit(user=bob).run("compare_claims", {"subject": "Arthur Sample"})[0])
    assert result["found"] is False


def test_assistant_finds_own_deceased_relatives_but_not_living_ones(imported, alice):
    kit = ToolKit(user=alice)
    found = json.loads(kit.run("compare_claims", {"subject": "Arthur Sample"})[0])
    assert found["found"] and found["subject"] == "Arthur Sample"
    living = json.loads(kit.run("compare_claims", {"subject": "Alice Sample"})[0])
    assert living.get("subject") != "Alice Sample"


def test_viewers_cannot_correct(imported, project, bob, bob_client):
    from projects.models import ProjectMember, Role

    ProjectMember.objects.create(project=project, user=bob, role=Role.VIEWER)
    arthur = Person.objects.get(project=project, external_id="@I1@")
    assert bob_client.get(f"/api/v1/projects/{project.id}/people/{arthur.id}").status_code == 200
    r = bob_client.post(f"/api/v1/projects/{project.id}/people/{arthur.id}/claims",
                        {"predicate": "name", "value": "X"}, content_type=JSON)  # fmt: skip
    assert r.status_code == 404


def test_gedcom_7_export(imported, alice_client, project):
    from genealogy.exporter import GEDCOM7_DATE, export_gedcom
    from genealogy.gedcom import parse

    r = alice_client.get(f"/api/v1/projects/{project.id}/gedcom", {"version": "7.0"})
    assert r.status_code == 200
    text = r.content.decode()
    head = text.split("0 @", 1)[0]
    assert "2 VERS 7.0" in head and "CHAR" not in head and "FORM" not in head
    assert "CONC" not in text  # GEDCOM 7 removed CONC
    assert "2 DATE ABT 1921" in text and "2 DATE BET 1990 AND 1992" in text
    records = parse(text)
    assert len([r for r in records if r.tag == "INDI"]) == 5
    assert (
        alice_client.get(f"/api/v1/projects/{project.id}/gedcom", {"version": "6"}).status_code
        == 422
    )
    # 5.5.1 stays the default.
    assert (
        "2 VERS 5.5.1" in alice_client.get(f"/api/v1/projects/{project.id}/gedcom").content.decode()
    )

    # Wording GEDCOM 7 can't parse is kept as a phrase.
    alice_client.post(
        f"/api/v1/projects/{project.id}/people/{Person.objects.get(name='Tom Sample').id}/claims",
        {"predicate": "birth date", "value": "summer 1952", "status": "remembered", "note": ""},
        content_type=JSON,
    )
    text = export_gedcom(project, "7.0")
    assert "2 DATE\n3 PHRASE summer 1952" in text
    for good in (
        "1921",
        "14 MAR 1988",
        "ABT 1921",
        "BET 1990 AND 1992",
        "FROM 1914 TO 1918",
        "BEF FEB 1953",
    ):
        assert GEDCOM7_DATE.fullmatch(good), good
    for bad in ("summer 1952", "c.1900", "1990-1992"):
        assert not GEDCOM7_DATE.fullmatch(bad), bad


def test_tree_graph(imported, alice_client, bob_client, project):
    data = alice_client.get(f"/api/v1/projects/{project.id}/tree-graph").json()
    by_name = {p["name"]: p for p in data["people"]}
    assert by_name["Arthur Sample"]["born"] == 1921 and by_name["Arthur Sample"]["died"] == 1988
    alice = by_name["Alice Sample"]
    assert alice["living"] and alice["born"] is None  # living: no dates on the chart
    arthur_id = by_name["Arthur Sample"]["id"]
    assert {"from": arthur_id, "to": alice["id"], "kind": "parent"} in data["links"]
    assert bob_client.get(f"/api/v1/projects/{project.id}/tree-graph").status_code == 404


AGREE = ["birth year or age", "place they lived"]


def test_saved_finds_back_facts(imported, alice_client, bob, bob_client, project):
    from explorer.models import BasketItem
    from projects.models import ProjectMember, Role

    tom = Person.objects.get(project=project, name="Tom Sample")
    saved = BasketItem.objects.create(
        project=project, connector="the-gazette", external_id="London/issue/28538/page/7207",
        title="The London Gazette, Issue 28538, Page 7207",
        url="https://www.thegazette.co.uk/London/issue/28538/page/7207", storage="reference_only",
    )  # fmt: skip
    other = Project.objects.create(owner=bob, title="Bob's")
    elsewhere = BasketItem.objects.create(project=other, connector="x", external_id="1", title="Not yours",
                                          storage="reference_only")  # fmt: skip
    url = f"/api/v1/projects/{project.id}/people/{tom.id}/claims"
    body = {"predicate": "occupation", "value": "Postman", "status": "documented", "note": "",
            "evidence": [{"basket_item_id": str(saved.id), "note": "Named as a temporary postman.",
                          "agreeing": AGREE}]}  # fmt: skip
    r = alice_client.post(url, body, content_type=JSON)
    assert r.status_code == 201
    claim_id = r.json()["id"]

    page = alice_client.get(f"/api/v1/projects/{project.id}/people/{tom.id}").json()
    occupation = next(f for f in page["facts"] if f["question"].lower() == "occupation")
    ev = occupation["answers"][0]["evidence"][0]
    assert ev["title"].startswith("The London Gazette") and ev["url"].endswith("/7207")
    assert (
        ev["what_it_says"] == "Named as a temporary postman."
        and ev["source"] == "Saved to your Research Basket"
    )

    # Someone else's saved item can't be used, and the same item isn't attached twice.
    add = f"/api/v1/projects/{project.id}/claims/{claim_id}/evidence"
    assert (
        alice_client.post(add, {"basket_item_id": str(elsewhere.id)}, content_type=JSON).status_code
        == 422
    )
    again = {"basket_item_id": str(saved.id), "agreeing": AGREE}
    assert alice_client.post(add, again, content_type=JSON).json() == {"added": 0}
    # Viewers can't add evidence; a saved item backing a fact can't be removed.
    ProjectMember.objects.create(project=project, user=bob, role=Role.VIEWER)
    assert (
        bob_client.post(add, {"basket_item_id": str(saved.id)}, content_type=JSON).status_code
        == 404
    )
    r = alice_client.delete(f"/api/v1/projects/{project.id}/basket/{saved.id}")
    assert r.status_code == 409 and "backing a fact" in r.json()["detail"]


def test_gedzip_includes_evidence_files_for_people_who_have_died(imported, alice_client, project):
    import io
    import zipfile

    from history.models import AssertionEvidence, LivingStatus

    def upload(name, data):
        r = alice_client.post(
            f"/api/v1/projects/{project.id}/files", {"file": SimpleUploadedFile(name, data)}
        )
        assert r.status_code == 201, r.content
        return FileAsset.objects.get(pk=r.json()["id"])

    def evidence_for(person, f):
        claim = Assertion.objects.filter(project=project, subject_id=person.id).first()
        AssertionEvidence.objects.create(assertion=claim, file=f)

    dead = Person.objects.filter(project=project, living_status=LivingStatus.DECEASED).first()
    maybe_living = (
        Person.objects.filter(project=project).exclude(living_status=LivingStatus.DECEASED).first()
    )
    assert dead and maybe_living
    letter = upload("letter.txt", b"Dear Tom, ...")
    evidence_for(dead, letter)
    evidence_for(maybe_living, upload("../secret note.txt", b"private"))

    r = alice_client.get(f"/api/v1/projects/{project.id}/gedzip")
    assert r.status_code == 200
    assert r["Content-Disposition"].endswith('.gdz"')
    z = zipfile.ZipFile(io.BytesIO(r.content))
    # Only the dead person's file; paths stay inside media/.
    assert sorted(z.namelist()) == ["gedcom.ged", "media/letter.txt"]
    assert z.read("media/letter.txt") == b"Dear Tom, ..."
    ged = z.read("gedcom.ged").decode()
    assert "2 VERS 7.0" in ged
    assert "0 @O1@ OBJE\n1 FILE media/letter.txt\n2 FORM " in ged
    assert ged.count("1 OBJE @O1@") == 1
    assert "secret" not in ged


def test_media_paths_are_safe_and_unique():
    from types import SimpleNamespace

    from genealogy.exporter import _media_path

    used: set = set()
    assert _media_path(SimpleNamespace(name=r"..\..\evil.jpg"), used) == "media/evil.jpg"
    assert _media_path(SimpleNamespace(name="evil.jpg"), used) == "media/evil (2).jpg"
    assert _media_path(SimpleNamespace(name="a/b:c?.png"), used) == "media/b_c_.png"
