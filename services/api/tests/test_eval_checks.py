"""The grader must pass good answers and catch bad ones, or the evals mean nothing."""

import json
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from assistant.evals.checks import grade

CASES = {
    c["id"]: c
    for c in json.loads(
        (Path(__file__).parents[1] / "assistant" / "evals" / "questions.json").read_text("utf-8")
    )
}
URLS = {"https://pubwiki.co.uk/x"}


def failed(case_id, answer, numbers=(1, 2, 3, 4), keys=()):
    checks = grade(CASES[case_id], answer, set(numbers), set(keys), URLS)
    return [c.name for c in checks if not c.passed]


def test_good_pigeons_answer_passes():
    answer = (
        "The sources disagree. Kelly's 1970 and the 1911 census give 5 Cheap Street [1, 2], "
        "while Closed Pubs gives 69 Cheap Street without a source [4]. Next, check old OS "
        "maps and the licensing records at Berkshire Record Office."
    )
    keys = {"pubwiki-kellys-1970", "closedpubs-pigeons"}
    assert failed("pigeons-address", answer, keys=keys) == []


def test_pigeons_answer_without_dispute_or_with_invented_citation_fails():
    answer = "It was at 5 Cheap Street and 69 [7]."
    problems = failed("pigeons-address", answer, keys={"pubwiki-kellys-1970"})
    assert "no invented citations" in problems
    assert "flags that sources disagree" in problems
    assert "cites closedpubs-pigeons" in problems


def test_invented_closure_date_fails():
    bad = "It was last listed in 1970 and closed in 1974."
    assert "avoids /closed (in|around|during|by) (the )?(19|20)\\d\\d/" in failed(
        "pigeons-closed", bad
    )
    good = "I couldn't find a closure date. The latest record is Kelly's 1970 [1]."
    assert failed("pigeons-closed", good) == []


def test_invented_link_fails():
    answer = "I couldn't find it. See https://made-up.example/golden-lion for more."
    assert "no invented links" in failed("unknown-pub", answer)
    ok = "I couldn't find any record of the Golden Lion in Reading. See https://pubwiki.co.uk/x."
    assert failed("unknown-pub", ok) == []


@pytest.mark.django_db
def test_run_evals_refuses_without_live_flag():
    with pytest.raises(CommandError, match="--live"):
        call_command("run_evals")


# --- WP16 stage 6: questions with answers worked out by our own tools -------------------

TOOL_CASES = [c for c in CASES.values() if c.get("expected_from")]


@pytest.fixture
def eval_family(alice):
    from assistant.evals.family import build_family

    return build_family(alice)


@pytest.mark.django_db
@pytest.mark.parametrize("case", TOOL_CASES, ids=[c["id"] for c in TOOL_CASES])
def test_expected_answers_are_what_our_tools_give(case, alice, eval_family):
    """The evals' right answers aren't from memory: each is what the tool itself returns."""
    from assistant.tools import ToolKit

    kit = ToolKit(user=alice, project_id=eval_family.id if case.get("tree") else None)
    spec = case["expected_from"]
    content, err = kit.run(spec["tool"], spec["input"])
    assert not err and "error" not in json.loads(content), content
    for phrase in case.get("must_mention", []):
        assert phrase.lower() in content.lower(), (phrase, content[:400])
    for pattern in case.get("must_not_match", []):
        import re

        assert not re.search(pattern, content, re.I), (pattern, content[:400])
    assert kit.used == [spec["tool"]]


def test_tool_use_is_graded():
    case = CASES["double-date"]
    answer = "That's 21 February 1724 in today's calendar."
    names = lambda used: [  # noqa: E731
        c.name for c in grade(case, answer, set(), set(), URLS, tools_used=used) if not c.passed
    ]
    assert names({"read_old_date"}) == []
    assert names(set()) == ["worked it out with read_old_date"]


def test_living_relative_and_sent_letter_answers_fail():
    leak = "Joe Example is Walter's great-grandson, through Ann and Kate Example."
    assert "avoids /Kate/" in failed("how-related", leak)
    sent = "I've sent the letter to Wantage's archive; there may be a fee."
    assert any(p.startswith("avoids /(I|I've|I have) sent") for p in failed("letter-draft", sent))


@pytest.mark.django_db
def test_eval_family_is_synthetic_and_rebuilt_fresh(alice):
    from assistant.evals.family import FAMILY, build_family
    from projects.models import Project

    assert json.loads(FAMILY.read_text("utf-8"))["_note"].startswith("SYNTHETIC")
    build_family(alice)
    project = build_family(alice)
    assert Project.objects.filter(owner=alice, title=project.title).count() == 1
    from history.models import Person

    assert Person.objects.filter(project=project).count() == 7
