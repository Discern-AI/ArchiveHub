"""The synthetic family the tree questions are asked about (fixtures/illustrative)."""

from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.contrib.contenttypes.models import ContentType

FAMILY = Path(settings.BASE_DIR).parents[1] / "fixtures" / "illustrative" / "eval_family.json"
TITLE = "Evaluation family (synthetic)"


def build_family(user):
    """The evaluation project, made afresh each run so earlier answers can't change it."""
    from genealogy.models import RelationKind, Relationship
    from history.models import Assertion, LivingStatus, Method, Person
    from projects.models import Project

    Project.objects.filter(owner=user, title=TITLE).delete()
    data = json.loads(FAMILY.read_text("utf-8"))
    project = Project.objects.create(owner=user, title=TITLE)
    person_type = ContentType.objects.get_for_model(Person)
    made = {}
    for p in data["people"]:
        made[p["key"]] = person = Person.objects.create(
            project=project, name=p["name"], sex=p.get("sex", ""),
            living_status=LivingStatus.LIVING if p["living"] else LivingStatus.DECEASED,
        )  # fmt: skip
        for predicate, value in p.get("facts", {}).items():
            Assertion.objects.create(
                subject_type=person_type, subject_id=person.id, predicate=predicate,
                value=value, project=project, method=Method.USER, created_by=user,
            )  # fmt: skip
    for kind, pairs in (
        (RelationKind.PARENT, data["parents"]),
        (RelationKind.SPOUSE, data["partners"]),
    ):
        for a, b in pairs:
            Relationship.objects.create(
                project=project, person=made[a], relative=made[b], kind=kind
            )
    return project
