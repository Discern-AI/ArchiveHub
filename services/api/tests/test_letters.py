"""Draft letters to archives (WP16 stage 6, ADR-062). All people are fictional."""

import json
from datetime import date

import pytest
from django.contrib.contenttypes.models import ContentType

from assistant.tools import ToolKit
from genealogy.letters import About, compose
from genealogy.models import ResearchLogEntry
from history.models import Assertion, LivingStatus, Person
from projects.models import Project

pytestmark = pytest.mark.django_db
JSON = "application/json"


@pytest.fixture
def family(alice):
    project = Project.objects.create(owner=alice, title="Synthetic family")
    walter = Person.objects.create(
        project=project, name="Walter Example", living_status=LivingStatus.DECEASED
    )
    for predicate, value in [
        ("baptism date", "4 May 1851"), ("baptism place", "Wantage, Berkshire, England"),
        ("burial date", "1902"), ("burial place", "Lemberg, Galicia, Austria"),
    ]:  # fmt: skip
        Assertion.objects.create(
            subject_type=ContentType.objects.get_for_model(Person), subject_id=walter.id,
            predicate=predicate, value=value, project=project,
        )  # fmt: skip
    ResearchLogEntry.objects.create(
        project=project, person=walter, where="FreeREG", searched_for="Walter Example, baptism",
        method="Wantage parish, 1849–1853", result="nothing", by=alice, searched_on=date(2026, 5, 1),
    )  # fmt: skip
    living = Person.objects.create(
        project=project, name="Sam Example", living_status=LivingStatus.LIVING
    )
    return project, walter, living


def test_compose_says_what_is_known_and_searched():
    about = About(
        name="Walter Example", born="4 May 1851, Wantage", places=["Wantage, Berkshire"],
        searched=[{"where": "FreeREG", "what": "baptism", "result": "nothing", "on": "May 2026"}],
    )  # fmt: skip
    d = compose(about, "Berkshire Record Office", "baptism", "His father was a carter.")
    assert d["subject"] == "Enquiry: a baptism for Walter Example (4 May 1851, Wantage)"
    body = d["body"]
    assert body.startswith("Dear Berkshire Record Office team,")
    assert "Born or baptised: 4 May 1851, Wantage" in body
    assert "His father was a carter." in body
    assert "- FreeREG (May 2026): baptism – nothing" in body
    assert "fee" in body and "[Your name]" in body
    assert "hasn't sent or saved it" in d["note"]
    with pytest.raises(ValueError):
        compose(about, "", "spaceship")


def test_letters_in_other_countries_suggest_their_language():
    d = compose(About(name="Jan Voorbeeld", places=["Leiden, Netherlands"]), "", "general")
    assert d["body"].startswith("Dear Sir or Madam,")
    assert any("Netherlands" in c and "own language" in c for c in d["checks"])
    uk = compose(About(name="A", places=["Wantage, Berkshire, England"]), "X", "general")
    assert not any("own language" in c for c in uk["checks"])


def test_api_draft_from_the_tree_and_log(family, alice_client, bob_client):
    project, walter, living = family
    url = f"/api/v1/projects/{project.id}/people/{walter.id}/letter"
    options = alice_client.get(url).json()
    assert {"key": "will", "label": "A will or probate record"} in options["wants"]
    assert options["to"][0]["name"] == "Royal Berkshire Archives (Berkshire Record Office)"
    d = alice_client.post(url, {"to": "Royal Berkshire Archives", "wants": "baptism"},
                          content_type=JSON).json()  # fmt: skip
    assert "Born or baptised: 4 May 1851, Wantage, Berkshire, England" in d["body"]
    assert "Died or buried: 1902, Lemberg, Galicia, Austria" in d["body"]
    assert "- FreeREG" in d["body"] and "nothing" in d["body"]
    assert any("own language" in c for c in d["checks"])  # Galicia
    assert ResearchLogEntry.objects.count() == 1  # nothing stored
    bad = alice_client.post(url, {"wants": "x"}, content_type=JSON)
    assert bad.status_code == 422
    assert bob_client.get(url).status_code == 404
    lurl = f"/api/v1/projects/{project.id}/people/{living.id}/letter"
    assert alice_client.get(lurl).status_code == 422
    assert alice_client.post(lurl, {"wants": "general"}, content_type=JSON).status_code == 422


def test_assistant_drafts_only_for_people_who_died(family, alice):
    project, walter, living = family
    kit = ToolKit(user=alice, project_id=project.id)
    content, err = kit.run("draft_letter", {"person": "Walter Example", "wants": "burial"})
    d = json.loads(content)
    assert not err and "Walter Example" in d["subject"] and "can't send" in d["note"]
    content, _ = kit.run("draft_letter", {"person": "Sam Example", "wants": "general"})
    assert "may be living" in content and "Sam Example" not in json.loads(content).get(
        "matches", []
    )
    content, _ = ToolKit(user=alice).run("draft_letter", {"person": "W", "wants": "general"})
    assert "isn't in a project" in content
