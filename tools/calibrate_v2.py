"""Validate offline by default. --run calls Gemini. --report uses saved votes only."""
import argparse
import json
import sys
import time
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evalplatform import judge, judge_v2 as model
from tools import label_reserve as form

FROZEN = "99bf6637eed75db54cdddf3f69a91dcd469aa48ee2ae37fa310f27a5012d46b8"
OUT = Path("calibration/judge_labels_v2.jsonl")
REPORT = Path("calibration/calibration_report_v2.md")


def metrics(pairs):
    n = len(pairs)
    if not n:
        return None, None
    a = sum(x for x, _ in pairs)
    b = sum(y for _, y in pairs)
    observed = Fraction(sum(x == y for x, y in pairs), n)
    expected = Fraction(a*b + (n-a)*(n-b), n*n)
    return observed, None if expected == 1 else (observed-expected)/(1-expected)


def fmt(x, spec=".3f"):
    return "undefined" if x is None else format(float(x), spec)


def report(human, votes):
    if len(human) != 20 or len(votes) != 20:
        raise ValueError("Need 20 paired records")
    pairs, parsed, notes = [], [], []
    for h, j in zip(human, votes):
        if h["label_id"] != j["label_id"]:
            raise ValueError("Unpaired labels")
        a, b = h["overall_pass"], j["overall_pass"]
        pairs.append((a, not a if b is None else b))
        if b is not None:
            parsed.append((a, b))
        if a != b:
            delta = "invalid output" if b is None else ", ".join(
                k for k, v in h["checks"].items() if v != j["checks"][k])
            notes.append(f"- Label {h['label_id']} ({h['case_id']}) differs on {delta}. "
                         f"Human {'pass' if a else 'fail'}, judge "
                         f"{'invalid' if b is None else 'pass' if b else 'fail'}.")
    p, k = metrics(pairs)
    pp, kp = metrics(parsed)
    met = p >= Fraction(4, 5) and k is not None and k >= Fraction(3, 5)
    lines = ["# Second calibration", "", f"Model `{judge.MODEL}` · judge-v2 · human labels at 79a1b22",
             "", "| Attempt | Answers | Agreement | Cohen’s κ | Invalid |",
             "|---|---:|---:|---:|---:|",
             "| [v1](calibration_report.md) | 40 | 40.0% | 0.091 | 2 |",
             f"| v2 | 20 | {fmt(p, '.1%')} | {fmt(k)} | {20-len(parsed)} |",
             "", "Thresholds met (80% agreement and κ ≥ 0.60) — " + ("YES" if met else "NO"),
             "", "As in v1, the primary calculation assigns the opposite human verdict "
             "to terminal parse failures. Observed votes below keep invalids separate.",
             f"Parsed only ({len(parsed)} answers) — agreement {fmt(pp, '.1%')}, κ {fmt(kp)}.",
             "", "| Human | Judge pass | Judge fail | Invalid |", "|---|---:|---:|---:|"]
    for a in [True, False]:
        lines.append(f"| {'Pass' if a else 'Fail'} | {parsed.count((a, True))} | "
                     f"{parsed.count((a, False))} | "
                     f"{sum(h['overall_pass']==a and j['overall_pass'] is None for h,j in zip(human,votes))} |")
    lines += ["", "## Disagreements", "", *(notes or ["None."]), "",
              "Review differences against the original answers before attributing errors. "
              "The sample, form and rubric changed. Eight question IDs recur across attempts. "
              "Each reserve answer moves agreement by five percentage points. "
              "These results measure agreement with labels, not independent factual accuracy."]
    return "\n".join(lines) + "\n"


def run(records, mode):
    items = form.prepare(records)
    human = form.resume(items, form.OUT)
    if len(human) != 20 or form.digest(form.OUT.read_bytes().replace(b"\r\n", b"\n")) != FROZEN:
        raise SystemExit("Expected the 20 frozen human labels from 79a1b22.")
    votes = [json.loads(line) for line in OUT.read_text().splitlines()] if OUT.exists() else []
    if len(votes) > 20:
        raise ValueError("Unexpected extra votes")
    pending = []
    for i, (s, case, answer) in enumerate(items):
        criteria = form.checks(case)
        body = model.request_body(form.RUBRIC.read_text(), case.question, answer, criteria)
        metadata = dict(form.identity(s, answer), judge_model=judge.MODEL, prompt_version="judge-v2",
                        request_sha256=form.digest(json.dumps(body, sort_keys=True).encode()))
        if i >= len(votes):
            pending.append((metadata, body, criteria))
            continue
        v = votes[i]
        if any(v[k] != value for k, value in metadata.items()):
            raise ValueError("Existing vote does not match the frozen request")
        if v["overall_pass"] is None:
            if len(v["failures"]) != 3 or v["checks"] is not None:
                raise ValueError("Invalid terminal failure")
        else:
            parsed = model.parse(json.dumps(dict(v["checks"], reason=v["reason"])), criteria)
            if parsed["overall_pass"] is not v["overall_pass"]:
                raise ValueError("Inconsistent saved vote")
    print(f"Frozen labels verified: 20/20 | recorded: {len(votes)}/20 | pending: {len(pending)}")
    if mode == "check":
        return
    if pending and mode == "report":
        raise SystemExit("Incomplete run. Use --run to resume.")
    if pending:
        key = judge.api_key()
        for i, (meta, body, criteria) in enumerate(pending):
            if i:
                time.sleep(5)
            vote = dict(meta, **model.grade(body, criteria, key))
            votes.append(vote)
            temp = OUT.with_suffix(".tmp")
            temp.write_text("".join(json.dumps(v) + "\n" for v in votes))
            temp.replace(OUT)
            print(f"Saved {len(votes)}/20", flush=True)
    result = report(human, votes)
    REPORT.write_text(result)
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for name in ("check", "run", "report"):
        group.add_argument("--" + name, dest="mode", action="store_const", const=name)
    parser.add_argument("--records", type=Path, default=form.RUN)
    args = parser.parse_args()
    run(args.records, args.mode or "check")
