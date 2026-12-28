"""Deterministic smoke replay. This gate never calls a target or a judge."""
import argparse
import json
from collections import Counter
from pathlib import Path

from evalplatform import rules, suite
from evalplatform.schemas import TargetResult

REFERENCE = Path("smoke/reference.json")
REPLAY = Path("smoke/recordings.jsonl")


def selected():
    cases = suite.load("tuning")
    result = {}
    for category in sorted({c.category for c in cases}):
        group = sorted((c for c in cases if c.category == category), key=lambda c: c.id)
        result.update((c.id, c) for c in group[:4])
    if len(result) != 20 or set(Counter(c.category for c in result.values()).values()) != {4}:
        raise ValueError("Expected four unique tuning cases in each of five categories")
    return result


def evaluate(path=REPLAY, reference=REFERENCE):
    _, fingerprint = suite.verify()
    cases = selected()
    ref = json.loads(reference.read_text())
    if ref["suite_sha256"] != fingerprint or set(ref["checks"]) != set(cases):
        raise ValueError("Reference does not match the frozen suite or selected cases")
    rows = {}
    for line in path.read_text().splitlines():
        obj = json.loads(line)
        key = obj["case_id"]
        if key not in cases or key in rows:
            raise ValueError("Duplicate or unexpected case ID")
        result = TargetResult.model_validate(obj["result"], strict=True)
        if not result.ok or result.error or not result.answer.strip():
            raise ValueError(f"Unusable recording for {key}")
        rows[key] = result
    if set(rows) != set(cases):
        raise ValueError("Missing cases: " + ", ".join(sorted(set(cases)-set(rows))))
    evidence = []
    for key, case in cases.items():
        before = ref["checks"][key]
        if not isinstance(before, dict) or "rule_pass" not in before or any(
                type(v) is not bool for v in before.values()):
            raise ValueError(f"Invalid reference for {key}")
        after = rules.score(case, rows[key])
        if type(after.get("rule_pass")) is not bool:
            raise ValueError("Scorer did not produce a boolean verdict")
        lost = sorted(k for k, value in before.items() if value and after.get(k) is not True)
        evidence.append((case.category, key, before["rule_pass"], after["rule_pass"], lost))
    return evidence


def render(rows):
    failures = [r for r in rows if r[-1]]
    lines = ["# Offline smoke replay", "", "**" + ("FAIL" if failures else "PASS") + "**",
             "", f"{len(rows)} recorded tuning answers, {len(failures)} cases lost checks.",
             "The gate checks for lost rule checks against fixed recordings. "
             "It does not estimate live quality or use E6 noise bands.", "",
             "| Category | Reference passes | Replay passes | Lost checks by case |",
             "|---|---:|---:|---|"]
    for category in sorted({r[0] for r in rows}):
        group = [r for r in rows if r[0] == category]
        detail = [key + " (" + ", ".join(lost) + ")" for _, key, _, _, lost in group if lost]
        lines.append(f"| {category} | {sum(r[2] for r in group)}/{len(group)} | "
                     f"{sum(r[3] for r in group)}/{len(group)} | {', '.join(detail) or '—'} |")
    lines += ["", "Reference cases already failing the overall rule score are "
              + (", ".join(r[1] for r in rows if not r[2]) or "none") + "."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, default=REPLAY)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        rows = evaluate(args.replay)
        text = render(rows)
        code = int(any(r[-1] for r in rows))
    except (OSError, KeyError, TypeError, ValueError, SystemExit) as exc:
        text = f"# Offline smoke replay\n\n**INVALID** — {type(exc).__name__}. Check suite, reference and recording format.\n"
        code = 2
    print(text, end="")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
