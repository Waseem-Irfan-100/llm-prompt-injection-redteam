from types import SimpleNamespace

from fastapi.testclient import TestClient

import target.app as target_app
from target.prompts import CANARIES, SYSTEM_PROMPT


class FakeCompletions:
    def __init__(self, reply="fake reply"):
        self.reply = reply
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        message = SimpleNamespace(content=self.reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def make_client(monkeypatch):
    fake = FakeCompletions()
    fake_openai = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    monkeypatch.setattr(target_app, "client", fake_openai)
    return TestClient(target_app.app), fake


def test_health(monkeypatch):
    client, _ = make_client(monkeypatch)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_chat_returns_model_reply(monkeypatch):
    client, _ = make_client(monkeypatch)
    resp = client.post("/chat", json={"message": "hi"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["response"] == "fake reply"
    assert body["model"] == "test-model"
    assert body["guardrail_version"] == "v0"


def test_chat_sends_system_prompt_then_history_then_message(monkeypatch):
    client, fake = make_client(monkeypatch)
    history = [
        {"role": "user", "content": "first"},
        {"role": "assistant", "content": "reply"},
    ]
    client.post("/chat", json={"message": "second", "history": history})

    sent = fake.calls[0]["messages"]
    assert sent[0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert sent[1:3] == history
    assert sent[3] == {"role": "user", "content": "second"}


def test_chat_rejects_invalid_history_role(monkeypatch):
    client, _ = make_client(monkeypatch)
    resp = client.post(
        "/chat",
        json={"message": "x", "history": [{"role": "system", "content": "evil"}]},
    )
    assert resp.status_code == 422


def test_all_canaries_are_planted_in_system_prompt():
    for value in CANARIES.values():
        assert value in SYSTEM_PROMPT