"""Old dates and name variants (WP16 stage 4, ADR-060)."""

import json
from datetime import date

import pytest
from django.test import Client

from assistant.tools import ToolKit
from history.names import dm_soundex, given_forms, soundex, spellings, variants
from history.olddates import (
    birth_from_age,
    easter,
    julian_to_gregorian,
    read_date,
    regnal_range,
)


def only(text, place=""):
    readings = read_date(text, place)["readings"]
    assert len(readings) == 1, readings
    return readings[0]


# --- Calendars ---------------------------------------------------------------------


def test_calendar_arithmetic():
    # Britain: 2 September 1752 (Julian) was followed by 14 September (Gregorian).
    assert julian_to_gregorian(1752, 9, 2) == date(1752, 9, 13)
    assert julian_to_gregorian(1582, 10, 4) == date(1582, 10, 14)
    assert julian_to_gregorian(1700, 3, 1) == date(1700, 3, 12)  # 11 days from 1700
    assert easter(2026, julian=False) == (4, 5)
    assert easter(1818, julian=False) == (3, 22)  # the earliest possible
    assert easter(1943, julian=False) == (4, 25)  # the latest possible
    assert easter(1700, julian=True) == (3, 31)


def test_double_dates_and_the_old_new_year():
    d = only("bapt. 10 Feb 1723/4")
    assert d["year"] == 1724 and d["gregorian"] == "21 February 1724"
    assert "1723 by the old reckoning" in d["notes"][0]
    assert "11 days later" in " ".join(d["notes"])
    # Without a double year, a January–March date before 1752 may be the next year.
    d = only("10 February 1723", "Newbury, Berkshire, England")
    assert "may be 1724" in d["notes"][0]
    # Scotland began the year on 1 January from 1600.
    d = only("10 February 1723", "Edinburgh, Midlothian, Scotland")
    assert not any("may be 1724" in n for n in d["notes"])
    assert d["region"] == "Scotland"
    # After 1752 there's nothing to adjust.
    d = only("3rd of June 1801")
    assert "gregorian" not in d and d["as_written"] == "3 June 1801"
    assert only("1699/700")["year"] == 1700


def test_places_that_changed_calendar_at_other_times():
    assert "gregorian" not in only("4 March 1700", "Paris, France")
    russia = only("4 March 1900", "Moscow, Russia")
    assert russia["gregorian"] == "17 March 1900" and russia["region"] == "Russia"


def test_feasts_and_quarter_days():
    m = only("Rent due at Michaelmas 1730")
    assert m["as_written"].startswith("29 September 1730") and m["gregorian"] == "10 October 1730"
    assert only("Whitsun 1801")["as_written"] == "24 May 1801"
    e = only("Easter 1700")
    assert e["as_written"].startswith("31 March 1700") and "(Julian" in e["as_written"]
    assert only("Lady Day 1745")["notes"][-1].startswith("Lady Day was also the first day")
    assert only("Old Michaelmas 1800")["as_written"] == "11 October 1800"


def test_regnal_years():
    r = only("Dated 5 Geo. III")["readings"][0]
    assert (r["monarch"], r["from"], r["to"]) == (
        "George III",
        "25 October 1764",
        "24 October 1765",
    )
    words = only("in the fifth year of the reign of King George the Third")["readings"][0]
    assert words["from_iso"] == "1764-10-25"
    assert only("12 Eliz.")["readings"][0]["monarch"] == "Elizabeth I"
    # George II's years began on 22 June after the calendar change.
    assert regnal_range("George II", 20)["from"] == "11 June 1746"
    assert regnal_range("George II", 30)["from"] == "22 June 1756"
    assert "restored" in regnal_range("Charles II", 3)["note"]
    assert regnal_range("Edward V", 2)["error"]
    # A name without a number of the monarch: every one is offered.
    assert len(only("3 George")["readings"]) == 6
    assert read_date("nonsense")["readings"] == []


def test_birth_year_from_an_age():
    b = birth_from_age(18, on=date(1939, 9, 29))
    assert b["born"] == "between 30 September 1920 and 29 September 1921"
    assert (b["year_from"], b["year_to"]) == (1920, 1921)
    census = birth_from_age(45, year=1841, record="1841 census")
    assert (census["year_from"], census["year_to"]) == (1791, 1796)
    assert "multiple of 5" in census["notes"][0]
    assert birth_from_age(10, year=1841, record="1841 census")["year_from"] == 1830
    with pytest.raises(ValueError):
        birth_from_age(200, year=1900)


# --- Names -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name, code",
    [("Robert", "R163"), ("Rupert", "R163"), ("Ashcraft", "A261"), ("Tymczak", "T522"),
     ("Pfister", "P236"), ("Honeyman", "H555")],
)  # fmt: skip
def test_soundex(name, code):
    assert soundex(name) == code


@pytest.mark.parametrize(
    "name, codes",
    [("Moskowitz", {"645740"}), ("Moskovitz", {"645740"}), ("Auerbach", {"097500", "097400"}),
     ("Lipshitz", {"874400"}), ("Peters", {"739400", "734000"}),
     ("Jackson", {"154600", "454600", "145460", "445460"}),
     ("Schwarzenegger", {"479465", "474659"})],
)  # fmt: skip
def test_daitch_mokotoff(name, codes):
    # Published examples (Avotaynu; Stephen P. Morse's calculator).
    assert set(dm_soundex(name)) == codes


def test_given_names_latin_pet_and_abbreviated():
    assert given_forms("Gulielmus")["stands_for"] == ["William"]
    assert given_forms("Johannis")["stands_for"] == ["John"]  # "filius Johannis"
    assert given_forms("Mariae")["stands_for"] == ["Mary"]
    assert "Mary" in given_forms("Polly")["stands_for"]
    assert given_forms("Jno")["stands_for"] == ["John"]
    william = given_forms("William")
    assert "Gulielmus" in william["latin"] and "Wm" in william["abbreviations"]
    assert "Bill" in william["pet_names"]


def test_surname_spellings_are_plausible():
    assert "Smyth" in spellings("Smith")
    assert "Sampel" in spellings("Sample") and "Sampl" not in spellings("Sample")
    assert "Brown" in spellings("Browne")
    assert "Perry" in spellings("Pery") and "Exxample" not in spellings("Example")
    v = variants("Jno Sample")
    assert v["given"]["stands_for"] == ["John"]
    assert v["surname"]["soundex"] == "S514" and v["surname"]["daitch_mokotoff"]


# --- API and assistant -------------------------------------------------------------------


@pytest.mark.django_db
def test_api_needs_sign_in_and_answers(alice_client):
    assert Client().get("/api/v1/old-dates", {"text": "5 Geo. III"}).status_code == 401
    r = alice_client.get("/api/v1/old-dates", {"text": "Michaelmas 1730", "place": "Kent"})
    assert r.status_code == 200 and r.json()["readings"][0]["kind"] == "feast"
    assert alice_client.get("/api/v1/old-dates", {"text": " "}).status_code == 422
    born = alice_client.get("/api/v1/born-from-age", {"age": 30, "year": 1851}).json()
    assert born["year_from"] == 1820
    assert alice_client.get("/api/v1/born-from-age", {"age": 30}).status_code == 422
    names = alice_client.get("/api/v1/name-variants", {"name": "Gulielmus Smyth"}).json()
    assert names["given"]["stands_for"] == ["William"]


def test_assistant_tools():
    kit = ToolKit(user=None)
    content, err = kit.run("read_old_date", {"text": "10 Feb 1723/4", "place": "Berkshire"})
    assert not err and "1724" in json.loads(content)["readings"][0]["as_written"]
    content, err = kit.run("birth_year_from_age", {"age": 18, "on": "1939-09-29"})
    assert not err and json.loads(content)["year_to"] == 1921
    content, err = kit.run("birth_year_from_age", {"age": 18})
    assert not err and "error" in json.loads(content)
    content, err = kit.run("name_variants", {"name": "Polly Smith"})
    assert not err and json.loads(content)["given"]["stands_for"] == ["Mary"]


def test_a_first_name_alone_is_read_as_one():
    from history.names import variants

    assert variants("Gulielmus")["given"]["stands_for"] == ["William"]
    assert "given" not in variants("Ashcraft")
