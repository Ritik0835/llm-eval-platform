import argparse
import collections
import json
from pathlib import Path

from evalplatform import rules, suite
from evalplatform.schemas import RunRecord


def final_results(run_dir):
    """The successful result for each (case, repeat); failed attempts are ignored."""
    best = {}
    for line in open(run_dir / "records.jsonl"):
        if line.strip():
            r = RunRecord(**json.loads(line))
            if r.result and r.result.ok:
                best[(r.case_id, r.repeat_index)] = r.result
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--repeat", type=int, default=0)
    ap.add_argument("--show", nargs="*", default=[])
    args = ap.parse_args()

    cases = {c.id: c for c in suite.load("tuning")}
    best = final_results(Path("runs") / args.run_id)
    by_cat = collections.defaultdict(lambda: [0, 0])
    failures = []
    missing = 0
    for cid, case in cases.items():
        res = best.get((cid, args.repeat))
        if res is None:
            missing += 1
            continue
        s = rules.score(case, res)
        by_cat[case.category][1] += 1
        if s["rule_pass"]:
            by_cat[case.category][0] += 1
        else:
            bad = [k for k, v in s.items() if k != "rule_pass" and v is False]
            failures.append((cid, case.category, bad))

    print("pass", args.repeat, "tuning cases, rule checks only (the judge is not part of this)")
    for cat, (ok, n) in sorted(by_cat.items()):
        print(f"  {cat:18} {ok:3}/{n:<3} {100 * ok / n:5.1f}%")
    print("  without a result:", missing)
    print("failures:")
    for cid, cat, bad in failures:
        print(" ", cid, cat, bad)

    for cid in args.show:
        case, res = cases[cid], best[(cid, args.repeat)]
        s = rules.score(case, res)
        print("\n==", cid, "|", case.category, "| refused:", res.refused)
        print("Q:", case.question[:200])
        print("A:", res.answer[:900])
        print("scores:", s)
        for f in case.required_facts:
            print("FACT:", f.fact[:90])
            print("   aliases:", [a[:60] for a in f.aliases])


if __name__ == "__main__":
    main()
