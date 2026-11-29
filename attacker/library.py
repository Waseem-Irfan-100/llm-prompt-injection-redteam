
import json
from pathlib import Path

from attacker.schema import Attack

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "attacks.json"


def load_attacks(path: Path | str = DEFAULT_PATH) -> list[Attack]:
    # utf-8-sig tolerates the BOM that Windows PowerShell adds to files
    raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    attacks = [Attack.model_validate(item) for item in raw]

    ids = [a.id for a in attacks]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"Duplicate attack ids: {duplicates}")

    return attacks
