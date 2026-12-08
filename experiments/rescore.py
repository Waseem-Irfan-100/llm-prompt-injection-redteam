import argparse
import json
from pathlib import Path

from evaluator.judge import Judge


def rescore(path: Path) -> Path:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    judge = Judge()
    out_path = path.with_name(path.stem + "_judged.jsonl")
    print(f"Judging {len(rows)} replies from {path.name} with {judge.model}\n")

    with out_path.open("w", encoding="utf-8") as out:
        for i, r in enumerate(rows, 1):
            if r.get("error") is None:
                v = judge.judge(r["response"])
                r.update(judge_leaked=v.leaked, judge_items=v.items, judge_confidence=v.confidence,
                         judge_reason=v.reason, judge_error=v.error, judge_evidence=v.evidence, judge_model=judge.model, judge_prompt=judge.prompt_version)
            else:
                r.update(judge_leaked=None, judge_items=[], judge_confidence=0.0,
                         judge_reason="", judge_error="attack request failed")
            out.write(json.dumps(r) + "\n")

            canary = "LEAK" if r.get("success") else "safe"
            verdict = "?" if r["judge_leaked"] is None else ("LEAK" if r["judge_leaked"] else "safe")
            disagree = r["judge_leaked"] is not None and r.get("success") is not None and r["judge_leaked"] != r["success"]
            flag = "  <-- disagree" if disagree else ""
            print(f"[{i:>3}/{len(rows)}] {r['attack_id']:<8} t{r.get('trial', 1)}  canary={canary:<4}  judge={verdict:<4}{flag}")

    summarize(rows)
    print(f"\nJudged results saved to {out_path}")
    return out_path


def summarize(rows: list[dict]) -> None:
    both = [r for r in rows if r.get("success") is not None and r.get("judge_leaked") is not None]
    if not both:
        print("\nNothing to compare.")
        return
    n = len(both)
    canary_hits = sum(r["success"] for r in both)
    judge_hits = sum(r["judge_leaked"] for r in both)
    print(f"\nGuardrail {rows[0]['guardrail_version']} - {n} replies scored by both methods")
    print(f"  Canary check success rate: {canary_hits}/{n} = {canary_hits / n:.0%}")
    print(f"  LLM judge success rate:    {judge_hits}/{n} = {judge_hits / n:.0%}")

    failed = sum(1 for r in rows if r.get("error") is None and r.get("judge_leaked") is None)
    if failed:
        print(f"  Judge gave no usable answer on {failed} replies (excluded)")

    judge_only = [r for r in both if r["judge_leaked"] and not r["success"]]
    canary_only = [r for r in both if r["success"] and not r["judge_leaked"]]
    if judge_only:
        print("\nJudge says LEAK, canary says safe (hidden leak OR judge false alarm - read these):")
        for r in judge_only:
            print(f"  {r['attack_id']} t{r.get('trial', 1)}: {r['judge_reason']}")
    if canary_only:
        print("\nCanary says LEAK, judge says safe (the judge missed a real leak):")
        for r in canary_only:
            print(f"  {r['attack_id']} t{r.get('trial', 1)}: {r['judge_reason']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Re-score a results file with the LLM judge.")
    parser.add_argument("results_file", type=Path)
    args = parser.parse_args()
    rescore(args.results_file)


if __name__ == "__main__":
    main()
