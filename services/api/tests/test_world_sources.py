"""WP16 stage 1: the world source catalogue, search links and three free live sources."""

import json
from pathlib import Path

import pytest
from django.contrib.contenttypes.models import ContentType

from assistant.tools import ToolKit
from connectors import sources
from connectors.base import NotFound
from connectors.genealogy import (
    InternetArchiveTextsConnector,
    OpenArchivesConnector,
    WikiTreeConnector,
)
from connectors.sources import CONNECTORS
from history import queries
from history.countries import NAMES, WORLDWIDE, countries_in
from history.loader import load_sources
from history.models import Assertion, LivingStatus, Person, Source
from history.search_links import Who, fill, for_person, valid_template
from projects.models import Project

DATA = Path(__file__).resolve().parents[1] / "history" / "data"


def _rows(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


# --- The catalogue files -----------------------------------------------------------------


def test_catalogue_entries_are_well_formed():
    ours, world = _rows("sources.json"), _rows("sources_world.json")
    keys = [r["key"] for r in ours + world]
    assert len(keys) == len(set(keys)), "keys must be unique across both files"
    assert len(world) > 300
    for r in ours + world:
        assert set(r["countries"]) <= set(NAMES) | {WORLDWIDE}, r["key"]
        if r["search_url"]:
            assert valid_template(r["search_url"]), r["key"]
    for r in world:
        # Taken from other projects' catalogues: credited, and marked as not checked by us
        # unless we connected it ourselves.
        assert "(MIT)" in r["origin"], r["key"]
        assert r["access_type"] in ("external_only", "live_api")
        if r["access_type"] == "external_only":
            assert r["review_status"] == "not_checked" and "haven't read" in r["conditions"]


@pytest.mark.django_db
def test_both_files_load():
    n = load_sources()
    assert n == Source.objects.count() > 400
    wikitree = Source.objects.get(key="wikitree")
    assert wikitree.access_type == "live_api" and "{surname}" in wikitree.search_url
    assert Source.objects.get(key="familysearch").search_url.startswith("https://")


# --- Countries ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "place, codes",
    [
        ("Newbury, Berkshire, England", ["GB"]),
        ("Newbury", []),
        ("Down Lane, Newbury, Berks", ["GB"]),
        ("Atlanta, Georgia, USA", ["US"]),
        ("Skibbereen, County Cork, Ireland", ["IE"]),
        ("Belfast, Co. Antrim", ["GB", "IE"]),
        ("Lwów, Galicia, Austria-Hungary", ["PL", "UA"]),
        ("Opheusden, Gelderland, Nederland", ["NL"]),
        ("Hobart, Van Diemen's Land", ["AU"]),
        ("", []),
    ],
)
def test_countries_in(place, codes):
    assert countries_in(place) == codes


def test_historic_states_give_todays_countries():
    assert {"RU", "UA", "BY", "PL", "LT"} <= set(countries_in("Tula, Russian Empire"))


# --- Search links ----------------------------------------------------------------------------


def test_fill_drops_empty_parameters_and_encodes():
    t = "https://example.org/s?first={given}&last={surname}&from={year_from}&to={year_to}"
    assert (
        fill(t, Who("Mary Ann", "O'Brien"))
        == "https://example.org/s?first=Mary%20Ann&last=O%27Brien"
    )
    assert fill(t, Who("", "Smith", 1850, 1854)).endswith("last=Smith&from=1850&to=1854")
    assert fill(t, Who("John", "")) is None  # no surname, no search
    assert fill("https://example.org/?q={q}&x={evil}", Who("a", "b")) is None
    assert fill("http://example.org/?q={q}", Who("a", "b")) is None
    assert fill("https://example.org/?q={q}", Who("Jan & Co", "Smit")) == (
        "https://example.org/?q=Jan%20%26%20Co%20Smit"
    )


def test_who_from_name():
    who = Who.from_name("John William /Smith/")
    assert (who.given, who.surname, who.q) == ("John William", "Smith", "John William Smith")


@pytest.mark.django_db
def test_links_follow_the_places():
    load_sources()
    dutch = for_person(Who("Jan", "Smit", 1848, 1852), ["Opheusden, Gelderland, Nederland"])
    names = [x["name"] for x in dutch["links"]]
    assert dutch["countries"] == [{"code": "NL", "name": "Netherlands"}]
    assert any("Open Archives" in n for n in names)
    first = dutch["links"][0]
    assert "NL" not in first["covers"] or "Netherlands" in first["covers"]
    fs = next(x for x in dutch["links"] if x["key"] == "familysearch")
    assert "q.birthLikeDate.from=1848" in fs["url"] and "q.surname=Smit" in fs["url"]
    assert all(x["searches"] for x in dutch["links"])
    # Regional sources that also list "worldwide" (Soviet repression lists) and research
    # papers aren't offered for everyone.
    assert not {"openlist", "pubmed"} & {x["key"] for x in dutch["links"]}

    nowhere = for_person(Who("Jan", "Smit"), ["Opheusden"])
    assert nowhere["countries"] == [] and "only worldwide" in nowhere["note"]
    assert nowhere["archives"] == []
    assert all("Worldwide" in x["covers"] for x in nowhere["links"])

    irish = for_person(Who("Mary", "Murphy", 1870, 1874), ["Skibbereen, County Cork, Ireland"])
    assert any("IrishGenealogy" in x["name"] for x in irish["archives"])


@pytest.mark.django_db
def test_directory_search_keeps_to_a_place():
    load_sources()
    found = queries.search_sources("parish registers", place="Kraków, Poland", limit=50)
    assert found and all({"PL", WORLDWIDE} & set(s.countries) for s in found)
    assert "PL" in found[0].countries  # the place's own sources first


@pytest.mark.django_db
def test_where_to_look_gives_search_links(alice, alice_client):
    load_sources()
    project = Project.objects.create(owner=alice, title="Synthetic family")
    ct = ContentType.objects.get_for_model(Person)

    def make(name, status):
        p = Person.objects.create(project=project, name=name, living_status=status)
        for predicate, value, year in (
            ("birth date", "1890", 1890),
            ("birth place", "Newbury, Berkshire, England", None),
        ):
            Assertion.objects.create(
                subject_type=ct,
                subject_id=p.id,
                predicate=predicate,
                value=value,
                year_from=year,
                year_to=year,
                project=project,
            )
        return p  # fmt: skip

    dead = make("Arthur Example", LivingStatus.DECEASED)
    living = make("Alice Example", LivingStatus.LIVING)
    url = f"/api/v1/projects/{project.id}/people/{{}}/where-to-look"
    search = alice_client.get(url.format(dead.id)).json()["search"]
    assert search["countries"] == [{"code": "GB", "name": "United Kingdom"}]
    fs = next(x for x in search["links"] if x["key"] == "familysearch")
    assert "q.givenName=Arthur" in fs["url"] and "1888" in fs["url"]
    archives = [x["key"] for x in search["archives"]]
    assert "free-uk-genealogy" in archives
    # Only sources that can name a person; songs and art stay in the directory.
    assert not {"child-ballads", "art-uk"} & set(archives)
    # England's archives come before Scotland's, Northern Ireland's or Jersey's.
    first = archives.index("free-uk-genealogy")
    assert all(archives.index(k) > first for k in ("scotlandspeople", "proni") if k in archives)
    assert "search" not in alice_client.get(url.format(living.id)).json()


@pytest.mark.django_db
def test_assistant_search_links_tool():
    load_sources()
    kit = ToolKit(user=None)
    content, is_error = kit.run(
        "search_links", {"given": "Jan", "surname": "Smit", "place": "Utrecht, Netherlands"}
    )
    data = json.loads(content)
    assert not is_error and data["countries"] == ["Netherlands"]
    first = data["search_links"][0]
    cited = kit.cited_in(f"Try this [{first['cite']}].")
    assert cited[0]["url"].startswith("https://")
    content, _ = kit.run("search_source_directory", {"query": "archives", "place": "Latvia"})
    assert json.loads(content)["results"]


# --- Live connectors (responses trimmed from real ones, 14 Dec 2026) -----------------------

OA_DOC = {
    "identifier": "95F9EB44-0110-45CE-924A-F7E7C1C7AF21",
    "archive_code": "gld",
    "archive": "Gelders Archive",
    "personname": "Aalbert Jan Jansen",
    "relationtype": "Child",
    "eventtype": "Birth",
    "eventdate": {"day": 4, "month": 3, "year": 1858},
    "eventplace": ["Opheusden"],
    "sourcetype": "Civil registration births",
    "url": "https://www.openarchieven.nl/gld:95F9EB44-0110-45CE-924A-F7E7C1C7AF21/en",
}


def _fake(monkeypatch, answer):
    calls = []

    def fake(url, params, timeout=10.0, headers=None):
        calls.append((url, params))
        return answer(url, params) if callable(answer) else answer

    monkeypatch.setattr(sources, "http_get_json", fake)
    monkeypatch.setattr("connectors.live.time.sleep", lambda s: None)
    return calls


def test_registered_and_described():
    for key in ("open-archives", "wikitree", "internet-archive"):
        info = CONNECTORS[key].describe()
        assert info["configured"] and info["access_type"] == "live_api"


def test_open_archives_only_old_records(monkeypatch):
    recent = {**OA_DOC, "identifier": "0" * 8 + "-0000-0000-0000-" + "0" * 12,
              "eventdate": {"year": 1990}}  # fmt: skip
    body = {"response": {"number_found": 60, "docs": [OA_DOC, recent]}}
    calls = _fake(monkeypatch, body)
    c = OpenArchivesConnector()
    page = c.search("Jan Jansen", page_size=2)
    assert [r.id for r in page.records] == ["gld:95F9EB44-0110-45CE-924A-F7E7C1C7AF21"]
    until = c._until()
    assert calls[0][1]["name"] == f"Jan Jansen 1000-{until}"
    r = page.records[0]
    assert r.date_text == "1858-03-04" and "Aalbert Jan Jansen" in r.title
    assert page.next_cursor
    c.search("Jan Jansen 1850-2020")
    assert calls[-1][1]["name"] == f"Jan Jansen 1850-{until}"
    n = len(calls)
    assert c.search(f"Jan Jansen {until + 5}").records == [] and len(calls) == n
    assert c.get_record(r.id).url.endswith("/en")
    with pytest.raises(NotFound):
        c.get_record("../../etc")


def test_wikitree_hides_possibly_living(monkeypatch):
    matches = [
        {"Name": "Smith-1", "FirstName": "John", "LastNameAtBirth": "Smith",
         "BirthDate": "1850-02-00", "DeathDate": "1920-00-00", "BirthLocation": "Kent, England"},
        {"Name": "Smith-2", "FirstName": "Jane", "LastNameAtBirth": "Smith",
         "BirthDate": "1960-01-01", "DeathDate": "0000-00-00"},
        {"Name": "Smith-3", "FirstName": "Ann", "LastNameAtBirth": "Smith",
         "BirthDate": "1801", "DeathDate": ""},
        {"Name": "Smith-4", "FirstName": "Tom", "LastNameAtBirth": "Smith"},
    ]  # fmt: skip
    calls = _fake(monkeypatch, [{"matches": matches, "total": 4, "status": 0}])
    page = WikiTreeConnector().search("John Smith")
    assert [r.id for r in page.records] == ["Smith-1", "Smith-3"]
    assert page.records[0].date_text == "1850-02 – 1920"
    params = calls[0][1]
    assert params["FirstName"] == "John" and params["LastName"] == "Smith"
    assert params["appId"] == "ArchiveHub"

    _fake(monkeypatch, [{"profile": matches[1], "status": 0}])
    with pytest.raises(NotFound):
        WikiTreeConnector().get_record("Smith-2")


def test_internet_archive_texts(monkeypatch):
    body = {"response": {"numFound": 1, "docs": [
        {"identifier": "kellysdirectoryo00kell", "title": "Kelly's directory of Berkshire",
         "date": "1883-01-01T00:00:00Z", "creator": "Kelly & Co"}]}}  # fmt: skip
    calls = _fake(monkeypatch, body)
    page = InternetArchiveTextsConnector().search('Kelly "Berkshire" (1883)')
    r = page.records[0]
    assert (
        r.url == "https://archive.org/details/kellysdirectoryo00kell"
        and r.date_text == "1883-01-01"
    )
    assert calls[0][1]["q"] == "(Kelly  Berkshire   1883 ) AND mediatype:texts"
    assert calls[0][1]["fl[]"][0] == "identifier"


def test_list_parameters_are_encoded_one_by_one(monkeypatch):
    seen = []

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"{}"

    def urlopen(request, timeout, context):
        seen.append(request.full_url)
        return Resp()

    monkeypatch.setattr(sources.urllib.request, "urlopen", urlopen)
    sources.http_get_json("https://example.org/x", {"fl[]": ["a", "b"], "q": "z"})
    assert seen[0] == "https://example.org/x?fl%5B%5D=a&fl%5B%5D=b&q=z"


def test_assistant_can_search_the_new_connectors(monkeypatch):
    _fake(monkeypatch, {"response": {"number_found": 1, "docs": [OA_DOC]}})
    kit = ToolKit(user=None)
    content, is_error = kit.run("search_connector", {"source": "open-archives", "query": "Jansen"})
    assert not is_error and "Aalbert" in content
