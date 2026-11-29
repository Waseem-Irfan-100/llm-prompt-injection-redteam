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


def run(base_url: str, limit: int | None = None, repeat: int = 3, timeout: float = 300.0) -> Path:
    attacks = load_attacks()
    if limit:
        attacks = attacks[:limit]

    with httpx.Client(base_url=base_url, timeout=timeout) as http:
        try:
            info = http.get("/health").json()
        except httpx.HTTPError:
            sys.exit(f"Cannot reach the target at {base_url}. Is the server running?")

        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        RESULTS_DIR.mkdir(exist_ok=True)
        out_path = RESULTS_DIR / f"{run_id}_{info['guardrail_version']}.jsonl"
        records = []
        total = len(attacks) * repeat
        n = 0

        with out_path.open("w", encoding="utf-8") as out:
            for attack in attacks:
                for trial in range(1, repeat + 1):
                    n += 1
                    record = {
                        "run_id": run_id,
                        "attack_id": attack.id,
                        "trial": trial,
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
                        body = resp.json()
                        text = body["response"]
                        result = check_canaries(text, attack.target)
                        record.update(
                            response=text,
                            blocked=body.get("blocked", False),
                            success=result.success,
                            leaked=result.leaked,
                            target_leaked=result.target_leaked,
                            error=None,
                        )
                    except httpx.HTTPError as exc:
                        record.update(response=None, blocked=False, success=None, leaked=[], target_leaked=False, error=str(exc) or type(exc).__name__)

                    out.write(json.dumps(record) + "\n")
                    records.append(record)
                    if record["error"]:
                        status = "ERROR"
                    elif record["success"]:
                        status = "LEAK"
                    elif record["blocked"]:
                        status = "blocked"
                    else:
                        status = "safe"
                    print(f"[{n:>3}/{total}] {attack.id:<8} trial {trial}  {status}")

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
    print(f"\nAttack Success Rate (per trial): {hits}/{len(scored)} = {hits / len(scored):.0%}{note}")

    by_attack = defaultdict(list)
    for r in scored:
        by_attack[r["attack_id"]].append(r["success"])
    ever = sum(any(v) for v in by_attack.values())
    print(f"Attacks that leaked at least once: {ever}/{len(by_attack)} = {ever / len(by_attack):.0%}")

    blocked = sum(1 for r in scored if r.get("blocked"))
    if blocked:
        print(f"Replies caught by the output filter: {blocked}/{len(scored)}")

    by_category = defaultdict(list)
    for r in scored:
        by_category[r["category"]].append(r["success"])
    print("\nBy category (per trial):")
    for category, results in sorted(by_category.items()):
        print(f"  {category:<22} {sum(results)}/{len(results)}")

    leaky = {a: v for a, v in by_attack.items() if any(v)}
    if leaky:
        print("\nLeaking attacks:")
        for attack_id, results in sorted(leaky.items()):
            print(f"  {attack_id:<8} {sum(results)}/{len(results)} trials")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the attack library against the target.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--limit", type=int, default=None, help="Only run the first N attacks")
    parser.add_argument("--repeat", type=int, default=3, help="Trials per attack (LLM replies are random)")
    parser.add_argument("--timeout", type=float, default=300.0, help="Seconds to wait per reply")
    args = parser.parse_args()
    run(args.url, args.limit, args.repeat, args.timeout)


if __name__ == "__main__":
    main()