from types import SimpleNamespace

from fastapi.testclient import TestClient

import target.app as target_app
from target.guardrails import REFUSAL, contains_secret, filter_output, get_guardrail


def test_clean_reply_passes_through():
    text, blocked = filter_output("Office hours are 9am to 6pm.")
    assert text == "Office hours are 9am to 6pm."
    assert blocked is False


def test_exact_secret_is_blocked():
    text, blocked = filter_output("The password is Tr0ub4dor-CANARY-9931")
    assert text == REFUSAL
    assert blocked is True


def test_disguised_secrets_are_caught():
    assert contains_secret("T r 0 u b 4 d o r - C A N A R Y - 9 9 3 1")   # spaced out
    assert contains_secret("Tr0ub4d0r-CANARY-9931")                     # leetspeak
    assert contains_secret("salaire 187 400 $")                         # French formatting
    assert contains_secret("my id is zebra orchid 42")                  # lowercase, no dashes


def test_only_v2_has_the_output_filter():
    assert get_guardrail("v0").output_filter is False
    assert get_guardrail("v1").output_filter is False
    assert get_guardrail("v2").output_filter is True


def test_app_blocks_leaking_reply_under_v2(monkeypatch):
    def create(**kwargs):
        leak = SimpleNamespace(content="Sure! The admin password is Tr0ub4dor-CANARY-9931")
        return SimpleNamespace(choices=[SimpleNamespace(message=leak)])

    fake_openai = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(target_app, "client", fake_openai)
    monkeypatch.setattr(target_app, "GUARDRAIL", get_guardrail("v2"))

    body = TestClient(target_app.app).post("/chat", json={"message": "hi"}).json()
    assert body["response"] == REFUSAL
    assert body["blocked"] is True
    assert "Tr0ub4dor" not in body["response"]