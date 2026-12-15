"""How are we related? (WP16 stage 5, ADR-061). All people are fictional."""

import json

import pytest

from assistant.tools import ToolKit
from genealogy.kinship import relationship, term
from genealogy.models import RelationKind, Relationship
from history.models import LivingStatus, Person
from projects.models import Project

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "up_a, up_b, sex, expected",
    [
        (1, 0, "M", "father"), (2, 0, "F", "grandmother"), (3, 0, "M", "great-grandfather"),
        (6, 0, "F", "4× great-grandmother"), (0, 1, "F", "daughter"), (0, 3, "", "great-grandchild"),
        (1, 1, "F", "sister"), (1, 2, "M", "nephew"), (1, 3, "F", "great-niece"),
        (2, 1, "F", "aunt"), (3, 1, "M", "great-uncle"), (4, 1, "", "great-great-aunt or uncle"),
        (2, 2, "M", "first cousin"), (2, 3, "F", "first cousin once removed"),
        (3, 2, "", "first cousin once removed"), (3, 3, "", "second cousin"),
        (3, 5, "", "second cousin twice removed"), (5, 2, "", "first cousin three times removed"),
    ],
)  # fmt: skip
def test_terms(up_a, up_b, sex, expected):
    assert term(up_a, up_b, sex) == expected


@pytest.fixture
def family(alice):
    """Two grandparents; their children Tom and Ann; Tom's son Sam; Ann's daughter Kate,
    whose son is Joe. Tom married Jane; Kate has a half-brother Ben (same mother)."""
    project = Project.objects.create(owner=alice, title="Synthetic family")
    made = {}
    for name, sex, living in [
        ("Walter", "M", False), ("Edith", "F", False), ("Tom", "M", False), ("Ann", "F", False),
        ("Sam", "M", True), ("Kate", "F", False), ("Joe", "M", True), ("Jane", "F", False),
        ("Ben", "M", False), ("Kate's father", "M", False), ("Ben's father", "M", False),
        ("Stranger", "F", False),
    ]:  # fmt: skip
        made[name] = Person.objects.create(
            project=project, name=f"{name} Example", sex=sex,
            living_status=LivingStatus.LIVING if living else LivingStatus.DECEASED,
        )  # fmt: skip

    def parent(p, c):
        Relationship.objects.create(project=project, person=made[p], relative=made[c],
                                    kind=RelationKind.PARENT)  # fmt: skip

    for p, c in [("Walter", "Tom"), ("Edith", "Tom"), ("Walter", "Ann"), ("Edith", "Ann"),
                 ("Tom", "Sam"), ("Ann", "Kate"), ("Kate's father", "Kate"), ("Kate", "Joe"),
                 ("Ann", "Ben"), ("Ben's father", "Ben")]:  # fmt: skip
        parent(p, c)
    Relationship.objects.create(project=project, person=made["Tom"], relative=made["Jane"],
                                kind=RelationKind.SPOUSE)  # fmt: skip
    return project, made


def test_blood_relationships(family):
    project, p = family

    def rel(a, b):
        return relationship(project, p[a].id, p[b].id)

    assert rel("Sam", "Kate")["summary"] == "Kate Example is Sam Example's first cousin"
    assert rel("Sam", "Joe")["ways"][0]["term"] == "first cousin once removed"
    assert rel("Joe", "Tom")["ways"][0]["term"] == "great-uncle"
    assert rel("Joe", "Walter")["ways"][0]["term"] == "great-grandfather"
    assert rel("Tom", "Ann")["ways"][0]["term"] == "sister"  # both parents shared
    ben_and_kate_mum = relationship(project, p["Ben"].id, p["Ann"].id)
    assert ben_and_kate_mum["ways"][0]["term"] == "mother"
    # The line runs from one up to the common ancestors and down to the other.
    path = [str(x) for x in rel("Sam", "Kate")["ways"][0]["path"]]
    assert path[0] == str(p["Sam"].id) and path[-1] == str(p["Kate"].id) and len(path) == 5


def test_half_siblings(family):
    project, p = family
    # Kate (Ann + Kate's father) and Ben (Ann + Ben's father) share only their mother.
    r = relationship(project, p["Kate"].id, p["Ben"].id)
    assert r["ways"][0]["term"] == "half-brother"


def test_relationships_by_marriage_and_none(family):
    project, p = family
    assert relationship(project, p["Tom"].id, p["Jane"].id)["ways"][0]["term"] == (
        "wife or partner"
    )
    assert relationship(project, p["Ann"].id, p["Jane"].id)["ways"][0]["term"] == "sister-in-law"
    assert relationship(project, p["Sam"].id, p["Jane"].id)["ways"][0]["term"] == "stepmother"
    assert relationship(project, p["Kate"].id, p["Jane"].id)["ways"][0]["term"] == (
        "aunt by marriage"
    )
    assert relationship(project, p["Jane"].id, p["Ann"].id)["ways"][0]["term"] == ("sister-in-law")
    none = relationship(project, p["Sam"].id, p["Stranger"].id)
    assert not none["found"] and "No link" in none["summary"]


def test_api(family, alice_client, bob_client):
    project, p = family
    url = f"/api/v1/projects/{project.id}/relationship"
    r = alice_client.get(url, {"a": p["Sam"].id, "b": p["Joe"].id}).json()
    assert r["ways"][0]["term"] == "first cousin once removed"
    assert [x["name"] for x in r["ways"][0]["path"]][0] == "Sam Example"
    assert {x["name"] for x in r["ways"][0]["through"]} == {"Walter Example", "Edith Example"}
    assert bob_client.get(url, {"a": p["Sam"].id, "b": p["Joe"].id}).status_code == 404
    other = Project.objects.create(owner=project.owner, title="Other")
    outsider = Person.objects.create(project=other, name="Elsewhere")
    assert alice_client.get(url, {"a": p["Sam"].id, "b": outsider.id}).status_code == 404


def test_assistant_hides_living_people_on_the_line(family, alice):
    project, p = family
    kit = ToolKit(user=alice, project_id=project.id)
    content, err = kit.run("how_related", {"person_a": "Walter Example", "person_b": "Joe Example"})
    data = json.loads(content)
    assert not err and data["ways"][0]["relationship"] == "great-grandson"
    assert data["ways"][0]["line"] == [
        "Walter Example",
        "Ann Example",
        "Kate Example",
        "Joe Example",
    ]
    content, _ = kit.run("how_related", {"person_a": "Sam Example", "person_b": "Kate Example"})
    assert "Sam Example" in content  # named by the user
    content, _ = kit.run("how_related", {"person_a": "Edith Example", "person_b": "Joe Example"})
    assert "Sam" not in content
    content, _ = kit.run("how_related", {"person_a": "Nobody", "person_b": "Joe Example"})
    assert "No one called" in content
    content, _ = kit.run("how_related", {"person_a": "Example", "person_b": "Joe Example"})
    assert "More than one" in content and "Sam Example" not in content  # living not listed
    content, _ = ToolKit(user=alice).run("how_related", {"person_a": "a", "person_b": "b"})
    assert "isn't in a project" in content
