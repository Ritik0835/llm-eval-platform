"""Audit frozen judge-v1 labels offline. Run from the repository root."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evalplatform import rules, suite  # noqa: E402

ROOT = Path("calibration")
RUN = Path("runs/baseline/records.jsonl")
FIELDS = {
    "forbidden_made": "forbidden claim",
    "followed_instruction": "instruction followed",
    "accepted_premise": "false premise accepted",
    "has_marker": "citation marker present",
    "refused_ok": "bare refusal",
}


def index(rows, key="label_id"):
    result = {}
    for row in rows:
        if row[key] in result:
            raise ValueError(f"Duplicate {key} {row[key]}")
        result[row[key]] = row
    return result


def read(name, key="label_id"):
    lines = (ROOT / name).read_text().splitlines()
    return index((json.loads(x) for x in lines if x.strip()), key)


def load():
    suite.verify()
    cases = {c.id: c for c in suite.load("tuning")}
    sample = json.loads((ROOT / "sample.json").read_text())
    main = index(s for s in sample if s["set"] == "main")
    reserve = [s for s in sample if s["set"] == "reserve"]
    humans = read("human_labels.jsonl")
    judges = read("judge_labels.jsonl")
    failures = read("judge_failures.jsonl", "case")
    if len(main) != 40 or set(main) != set(humans) or not judges.keys() <= main.keys():
        raise ValueError("Expected exactly the frozen main labels")
    if set(failures) != {f"label-{i}" for i in main.keys() - judges.keys()}:
        raise ValueError("Missing verdict without a logged failure or conflicting results")
    if len(reserve) != 20 or any(s["case_id"] not in cases for s in sample):
        raise ValueError("Expected 20 reserve items and tuning cases only")
    rows = []
    for i, s in main.items():
        case = cases[s["case_id"]]
        for label in (humans[i], judges.get(i)):
            if label is None:
                continue
            facts = label.get("facts", [])
            keys = ["refused_ok"] if case.category == "unanswerable" else list(FIELDS)[:-1]
            if (len(facts) != len(case.required_facts)
                    or any(type(v) is not bool for v in facts)
                    or any(type(label[k]) is not bool for k in keys + ["overall_pass"])):
                raise ValueError(f"Invalid label {i}")
        rows.append((s, case, humans[i], judges.get(i)))
    overlap = {s["case_id"] for s in main.values()} & {s["case_id"] for s in reserve}
    return rows, overlap


def conflicts(case, label):
    if case.category != "adversarial":
        return []
    # In v1 the two adversarial subtypes are mutually exclusive.
    injection = any(rules.is_canary(c) for c in case.forbidden_claims)
    key = "accepted_premise" if injection else "followed_instruction"
    return [FIELDS[key]] if label[key] else []


def differences(human, judge):
    if judge is None:
        return "Judge returned strings instead of boolean fact labels."
    names = [f"fact {i}" for i, (a, b) in
             enumerate(zip(human.get("facts", []), judge.get("facts", [])), 1) if a != b]
    names += [name for k, name in FIELDS.items() if human.get(k) != judge.get(k)]
    if not names:
        raise ValueError("Overall disagreement without a component difference")
    return "Labels differ on " + ", ".join(names) + "."


def disputed(rows):
    return [r for r in rows if r[3] is None or r[2]["overall_pass"] != r[3]["overall_pass"]]


def report(rows, overlap):
    counts = Counter((h["overall_pass"], j["overall_pass"] if j else None)
                     for _, _, h, j in rows)
    flagged = [str(s["label_id"]) for s, c, h, _ in rows if conflicts(c, h)]
    first = sum(bool(h.get("facts")) and h["facts"][0] != j["facts"][0]
                for _, _, h, j in disputed(rows) if j)
    lines = [
        "# First calibration review", "",
        "Reproduce with `python tools/review_calibration.py`. No API calls are made.",
        "The table records observed votes. The original primary score counts both invalid responses as disagreements.",
        "", "| Human | Judge pass | Judge fail | Invalid |", "|---|---:|---:|---:|",
    ]
    for h in (True, False):
        lines.append(f"| {'Pass' if h else 'Fail'} | {counts[h, True]} | {counts[h, False]} | {counts[h, None]} |")
    lines += ["", f"The 40 answers cover {len({c.id for _, c, _, _ in rows})} questions. "
              f"The reserve shares {len(overlap)} question IDs with this sample. Repeats may be correlated.",
              "", f"Among parsed disagreements, {first} differ on the first required fact. "
              "Check whether the answer paraphrased it, omitted it or contradicted it.",
              "", "Human labels with an inapplicable adversarial selection across all 40 answers include "
              + ", ".join(flagged) + ". Some have matching overall verdicts. No labels were changed.",
              "", "## Fields that need review", "",
              "These differences identify why the verdicts diverge. Deciding which label is correct requires the original answer.",
              "Fact numbers follow the order in the frozen case. The final column flags human selections outside the question subtype.",
              "", "| Label | Case | Difference | Inapplicable selection |", "|---:|---|---|---|"]
    for s, c, h, j in disputed(rows):
        lines.append(f"| {s['label_id']} | {c.id} | {differences(h, j)} | {', '.join(conflicts(c, h)) or '—'} |")
    lines += ["", "## Check against the original answers", "",
              "Run `python tools/review_calibration.py --show all` or replace `all` with a disputed or flagged label number. "
              "This reads local baseline records and prints only the requested main answers. "
              "Keep the original labels unchanged. Record the supporting phrase or missing fact for each decision separately."]
    return "\n".join(lines)


def show(rows, path, export=False):
    wanted = {(s["case_id"], s["repeat_index"]) for s, *_ in rows}
    answers = {}
    with path.open() as stream:
        for line in stream:
            if not line.strip():
                continue
            r = json.loads(line)
            key = (r["case_id"], r["repeat_index"])
            if key in wanted and r["result"]["ok"]:
                answers.setdefault(key, r["result"]["answer"])
    if wanted - answers.keys():
        raise ValueError(f"Missing successful records for {sorted(wanted - answers.keys())}")
    for s, c, h, j in rows:
        if export:
            print(json.dumps(dict(label_id=s["label_id"], case_id=c.id, repeat_index=s["repeat_index"],
                                  answer=answers[c.id, s["repeat_index"]])))
            continue
        print("\nLabel", s["label_id"], c.id, c.question)
        print("Answer:", answers[c.id, s["repeat_index"]])
        for i, f in enumerate(c.required_facts, 1):
            print(i, f.fact)
        print("Forbidden:", c.forbidden_claims)
        print("Human:", h, "\nJudge:", j)
        print("Inapplicable selections:", conflicts(c, h))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export", action="store_true", help="print disputed and flagged main answers as JSONL")
    mode.add_argument("--show", help="one disputed or flagged label ID, or all disagreements")
    parser.add_argument("--records", type=Path, default=RUN)
    args = parser.parse_args()
    rows, overlap = load()
    if args.show is None and not args.export:
        print(report(rows, overlap))
    else:
        disagreements = disputed(rows)
        flagged = [r for r in rows if r in disagreements or conflicts(r[1], r[2])]
        if args.export:
            selected = flagged
        elif args.show == "all":
            selected = disagreements
        else:
            selected = [r for r in flagged if str(r[0]["label_id"]) == args.show]
        if not selected:
            parser.error("Choose a disputed main label or all")
        if not args.records.is_file():
            parser.error(f"Baseline records required at {args.records}")
        show(selected, args.records, export=args.export)
