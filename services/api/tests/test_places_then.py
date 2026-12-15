"""Places as they were in a given year (WP16 stage 6, ADR-062)."""

import json

import pytest

from assistant.tools import ToolKit
from history.places_then import _places, find, place_then


@pytest.mark.parametrize(
    "place, year, state, called, today",
    [
        ("Lemberg, Galicia", 1890, "Austria", "Lemberg, Galicia, Austria", "Ukraine"),
        ("Lviv, Ukraine", 1930, "Poland", "Lviv, Poland", "Ukraine"),
        ("Rzeszów", 1900, "Austria", "Rzeszów, Galicia, Austria", "Poland"),
        ("Strassburg, Germany", 1900, "German Empire", "Strassburg, Elsass-Lothringen, Germany", "France"),
        ("Posen", 1880, "Prussia", "Posen, Prussia", "Poland"),
        ("Abingdon, Berkshire", 1900, "England", "Abingdon, Berkshire, England", "Oxfordshire, England"),
        ("Abingdon", 1990, "England", "Abingdon, Oxfordshire, England", "Oxfordshire, England"),
        ("Oakham", 1980, "England", "Oakham, Leicestershire, England", "Rutland, England"),
        ("Cork", 1930, "Irish Free State", "Cork, Irish Free State", "Ireland"),
        ("Helsingfors", 1850, "Russian Empire", "Helsingfors, Finland, Russian Empire", "Finland"),
        ("Galicia", 1850, "Austria", "Galicia, Austria", "Poland and Ukraine"),
        ("Vilnius", 1930, "Poland", "Vilnius, Poland", "Lithuania"),
        ("St. John's, Newfoundland", 1930, "Dominion", "St. John's, Newfoundland", "Canada"),
    ],
)  # fmt: skip
def test_places_as_they_were(place, year, state, called, today):
    r = place_then(place, year)
    assert r["found"] and len(r["then"]) == 1, r
    assert state in r["then"][0]["state"]
    assert r["then"][0]["called"] == called
    assert r["today"] == today and r["basis"]


def test_year_of_change_shows_both():
    r = place_then("Strasbourg", 1871)
    assert [p["state"].split(" ")[0] for p in r["then"]] == ["France", "German"]
    assert "year of change" in r["summary"]


@pytest.mark.parametrize(
    "place",
    ["Clare, Suffolk", "Acton, Suffolk", "Galicia, Spain", "Newbury, Berkshire, England",
     "St Ives, Cornwall", "Kerry, Montgomeryshire", "Monmouth, New Jersey, USA"],
)  # fmt: skip
def test_same_names_elsewhere_are_not_matched(place):
    r = place_then(place, 1900)
    assert not r["found"] and "no change of country or county" in r["summary"]


def test_table_is_well_formed():
    for entry in _places():
        periods = entry["periods"]
        assert entry["basis"] and entry["countries"] and entry["match"], entry["key"]
        assert all(p["from"] <= p["to"] for p in periods), entry["key"]
        # Each period starts where the last ended (or the year after): no gaps.
        for a, b in zip(periods, periods[1:], strict=False):
            assert b["from"] in (a["to"], a["to"] + 1), (entry["key"], a, b)
        assert periods[-1]["to"] == 2100
        assert all(t == t.lower() for t in entry["match"])
        assert find(entry["match"][0]) is entry


def test_before_the_table_starts():
    r = place_then("Abingdon", 1200)
    assert r["found"] and r["then"] == [] and "starts in" in r["summary"]


@pytest.mark.django_db
def test_api_and_tool(alice_client, alice):
    r = alice_client.get("/api/v1/place-then", {"place": "Kishinev", "year": 1900}).json()
    assert "Bessarabia" in r["then"][0]["called"]
    assert alice_client.get("/api/v1/place-then", {"place": " ", "year": 1900}).status_code == 422
    assert alice_client.get("/api/v1/place-then", {"place": "X", "year": 3000}).status_code == 422
    content, err = ToolKit(user=alice).run("place_then", {"place": "Reval", "year": 1900})
    assert not err and json.loads(content)["today"] == "Estonia"
