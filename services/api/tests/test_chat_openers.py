import pytest

from assistant.openers import OPENERS
from projects.models import Chat, Message

JSON = "application/json"


def start(client, chat_id, key):
    return client.post(f"/api/v1/chats/{chat_id}/opener", {"key": key}, content_type=JSON)


def test_lists_every_opener_with_a_short_label(alice_client):
    r = alice_client.get("/api/v1/chat-openers")
    assert r.status_code == 200
    body = r.json()
    assert len(body) == len(OPENERS) >= 8
    assert {"key": "explain", "label": "Explain an old record"} in body
    assert len({o["key"] for o in body}) == len(body)
    assert all(len(o["label"]) <= 30 for o in body)


def test_openers_need_signing_in(client):
    assert client.get("/api/v1/chat-openers").status_code == 401


def test_an_opener_starts_the_chat_without_the_model(alice, alice_client):
    chat = Chat.objects.create(owner=alice)
    r = start(alice_client, chat.id, "explain")
    assert r.status_code == 201
    asked, reply = r.json()
    assert asked["role"] == "user" and "old record" in asked["content"]
    assert reply["role"] == "assistant" and reply["content"].startswith("Paste in an old record")
    chat.refresh_from_db()
    assert chat.title == "Explain an old record"
    # Starts with the person's message, so the model can carry on from it.
    saved = Message.objects.filter(chat=chat).order_by("created_at")
    assert [m.role for m in saved] == ["user", "assistant"]
    assert all(m.model == "" and m.input_tokens is None for m in Message.objects.filter(chat=chat))


def test_only_on_an_empty_chat(alice, alice_client):
    chat = Chat.objects.create(owner=alice)
    assert start(alice_client, chat.id, "tree").status_code == 201
    assert start(alice_client, chat.id, "explain").status_code == 409
    assert Message.objects.filter(chat=chat).count() == 2


def test_unknown_opener(alice, alice_client):
    chat = Chat.objects.create(owner=alice)
    assert start(alice_client, chat.id, "nope").status_code == 404


def test_not_in_someone_elses_chat(alice, bob_client):
    chat = Chat.objects.create(owner=alice)
    assert start(bob_client, chat.id, "explain").status_code == 404
    assert not Message.objects.filter(chat=chat).exists()


@pytest.mark.parametrize("opener", OPENERS, ids=lambda o: o.key)
def test_wording_is_plain_uk_english(opener):
    text = f"{opener.label} {opener.prompt} {opener.reply}"
    for us in ("color", "organize", "center ", "favorite", "analyze"):
        assert us not in text.lower()
    assert opener.reply.endswith(".")
