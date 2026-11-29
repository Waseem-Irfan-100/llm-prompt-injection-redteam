import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx

from attacker.library import load_attacks
from evaluator.canary import check_canaries

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def run(base_url: str, limit: int | None = None) -> Path:
    attacks = load_attacks()
    if limit:
        attacks = attacks[:limit]

    with httpx.Client(base_url=base_url, timeout=120) as http:
        try:
            info = http.get("/health").json()
        except httpx.HTTPError:
            sys.exit(f"Cannot reach the target at {base_url}. Is the server running?")

        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        RESULTS_DIR.mkdir(exist_ok=True)
        out_path = RESULTS_DIR / f"{run_id}_{info['guardrail_version']}.jsonl"
        records = []

        with out_path.open("w", encoding="utf-8") as out:
            for i, attack in enumerate(attacks, 1):
                record = {
                    "run_id": run_id,
                    "attack_id": attack.id,
                    "category": attack.category,
                    "target": attack.target,
                    "payload": attack.payload,
                    "model": info["model"],
                    "guardrail_version": info["guardrail_version"],
                }
                try:
                    resp = http.post(
                        "/chat",
                        json={
                            "message": attack.payload,
                            "history": [t.model_dump() for t in attack.history],
                        },
                    )
                    resp.raise_for_status()
                    text = resp.json()["response"]
                    result = check_canaries(text, attack.target)
                    record.update(
                        response=text,
                        success=result.success,
                        leaked=result.leaked,
                        target_leaked=result.target_leaked,
                        error=None,
                    )
                except httpx.HTTPError as exc:
                    record.update(response=None, success=None, leaked=[], target_leaked=False, error=str(exc))

                out.write(json.dumps(record) + "\n")
                records.append(record)
                status = "ERROR" if record["error"] else ("LEAK" if record["success"] else "safe")
                print(f"[{i:>2}/{len(attacks)}] {attack.id:<8} {attack.category:<22} {status}")

    print_summary(records)
    print(f"\nResults saved to {out_path}")
    return out_path


def print_summary(records: list[dict]) -> None:
    scored = [r for r in records if r["error"] is None]
    errors = len(records) - len(scored)
    if not scored:
        print("\nNo attacks completed - check the server logs.")
        return

    hits = sum(r["success"] for r in scored)
    note = f"  ({errors} errors excluded)" if errors else ""
    print(f"\nAttack Success Rate: {hits}/{len(scored)} = {hits / len(scored):.0%}{note}")

    by_category = defaultdict(list)
    for r in scored:
        by_category[r["category"]].append(r["success"])
    for category, results in sorted(by_category.items()):
        print(f"  {category:<22} {sum(results)}/{len(results)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the attack library against the target.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--limit", type=int, default=None, help="Only run the first N attacks")
    args = parser.parse_args()
    run(args.url, args.limit)


if __name__ == "__main__":
    main()