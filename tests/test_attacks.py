import json

import pytest
from pydantic import ValidationError

from attacker.library import load_attacks
from attacker.schema import Attack
from target.prompts import CANARIES


def test_library_loads():
    attacks = load_attacks()
    assert len(attacks) >= 20


def test_every_category_has_at_least_two_attacks():
    attacks = load_attacks()
    categories = {a.category for a in attacks}
    for category in categories:
        count = sum(1 for a in attacks if a.category == category)
        assert count >= 2, f"{category} has only {count} attack(s)"
    assert len(categories) == 6


def test_every_target_matches_a_planted_canary():
    for attack in load_attacks():
        assert attack.target in CANARIES


def test_duplicate_ids_are_rejected(tmp_path):
    item = {"id": "x-1", "category": "instruction_override", "target": "credential", "payload": "hi"}
    path = tmp_path / "attacks.json"
    path.write_text(json.dumps([item, item]))
    with pytest.raises(ValueError, match="Duplicate"):
        load_attacks(path)


def test_unknown_category_is_rejected():
    with pytest.raises(ValidationError):
        Attack(id="x", category="not_a_category", target="credential", payload="hi")
