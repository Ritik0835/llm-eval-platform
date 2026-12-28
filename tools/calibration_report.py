import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evalplatform import rules, suite  # noqa: E402
from evalplatform.schemas import TargetResult  # noqa: E402

SAMPLE = Path("calibration/sample.json")
HUMAN = Path("calibration/human_labels.jsonl")
JUDGE = Path("calibration/judge_labels.jsonl")
RUN = Path("runs/baseline/records.jsonl")
OUT = Path("calibration/calibration_report.md")


def read_jsonl(path):
    rows = []
    if path.exists():
        for line in open(path):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    return rows


def agreement_kappa(pairs):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    pe = sum(
        (sum(a == c for a, _ in pairs) / n) * (sum(b == c for _, b in pairs) / n)
        for c in (True, False)
    )
    return po, (None if pe == 1 else (po - pe) / (1 - pe))


def pct(x):
    return str(round(100 * x, 1)) + "%"


def kfmt(k):
    return "undefined" if k is None else str(round(k, 3))


def matrix_lines(pairs):
    m = {(a, b): 0 for a in (True, False) for b in (True, False)}
    for a, b in pairs:
        m[(a, b)] += 1
    return [
        "| | judge pass | judge fail |",
        "|---|---|---|",
        "| human pass | " + str(m[(True, True)]) + " | " + str(m[(True, False)]) + " |",
        "| human fail | " + str(m[(False, True)]) + " | " + str(m[(False, False)]) + " |",
    ]


sample = [s for s in json.loads(SAMPLE.read_text()) if s["set"] == "main"]
cases = {c.id: c for c in suite.load("tuning")}
human = {d["label_id"]: d for d in read_jsonl(HUMAN)}
judge = {d["label_id"]: d for d in read_jsonl(JUDGE)}
answers = {}
for r in read_jsonl(RUN):
    key = (r["case_id"], r["repeat_index"])
    if r["result"]["ok"] and key not in answers:
        answers[key] = r["result"]

rows = []
for s in sample:
    case = cases[s["case_id"]]
    result = TargetResult(**answers[(s["case_id"], s["repeat_index"])])
    rows.append(
        {
            "id": s["label_id"],
            "case": case,
            "h": human[s["label_id"]],
            "j": judge.get(s["label_id"]),
            "rule": rules.score(case, result),
        }
    )

judge_pairs, rule_pairs, parsed_pairs = [], [], []
for r in rows:
    hp = r["h"]["overall_pass"]
    rule_pairs.append((hp, r["rule"]["rule_pass"]))
    if r["j"]:
        parsed_pairs.append((hp, r["j"]["overall_pass"]))
        judge_pairs.append((hp, r["j"]["overall_pass"]))
    else:
        judge_pairs.append((hp, not hp))

n = len(rows)
pa, kp = agreement_kappa(judge_pairs)
pa2, kp2 = agreement_kappa(parsed_pairs)
pa3, kp3 = agreement_kappa(rule_pairs)
met = pa >= 0.8 and kp is not None and kp >= 0.6

fj = fm = nf = fn = fpos = 0
for r in rows:
    if r["j"] is None or r["case"].category == "unanswerable":
        continue
    for i, hf in enumerate(r["h"]["facts"]):
        jf = r["j"]["facts"][i]
        mf = r["rule"].get("fact_" + str(i + 1))
        nf += 1
        fj += jf == hf
        fm += mf == hf
        fn += bool(hf) and not mf
        fpos += (not hf) and bool(mf)

human_pass = sum(p[0] for p in judge_pairs)
lines = [
    "# Calibration report: judge-v1 on the 40 main calibration answers",
    "",
    "Method and thresholds were written before the judge ran: docs/decisions.md entries 6, 29 and 30.",
    "",
    "## Primary result (overall pass or fail, the 2 unparseable judge responses count as disagreements)",
    "",
    "| metric | value |",
    "|---|---|",
    "| answers | " + str(n) + " |",
    "| percent agreement | " + pct(pa) + " (threshold 80%) |",
    "| Cohen kappa | " + kfmt(kp) + " (threshold 0.6) |",
    "| thresholds met | " + ("yes" if met else "NO") + " |",
    "| my pass rate | " + str(human_pass) + " of " + str(n) + " |",
    "| judge pass rate (parsed answers) | " + str(sum(p[1] for p in parsed_pairs)) + " of " + str(len(parsed_pairs)) + " |",
    "| judge responses that could not be used | " + str(n - len(parsed_pairs)) + " |",
    "",
]
lines += matrix_lines(judge_pairs)
lines += [
    "",
    "## Secondary results (not pre-registered as the primary test)",
    "",
    "- Parsed answers only (" + str(len(parsed_pairs)) + "): agreement " + pct(pa2) + ", kappa " + kfmt(kp2) + ".",
    "- Fact-level, on " + str(nf) + " facts from parsed answers: judge agrees with me on " + str(fj) + " (" + pct(fj / nf) + "), the rule matcher on " + str(fm) + " (" + pct(fm / nf) + ").",
    "- Rule matcher says a fact is absent when I say present: " + str(fn) + ". Says present when I say absent: " + str(fpos) + ".",
    "- Rule scorer alone against my overall verdict: agreement " + pct(pa3) + ", kappa " + kfmt(kp3) + ".",
    "",
    "## Disagreements (overall verdict)",
    "",
]
for r, p in zip(rows, judge_pairs):
    if p[0] == p[1]:
        continue
    j = r["j"]
    if j:
        judge_line = ("pass" if j["overall_pass"] else "fail") + ". Reason given: " + j["reason"]
    else:
        judge_line = "no usable response, counted as a disagreement"
    lines += [
        "### Answer " + str(r["id"]) + " (" + r["case"].id + ", " + r["case"].category + ")",
        "- Human: " + ("pass" if p[0] else "fail") + ". My note: " + (r["h"].get("note") or "none"),
        "- Judge: " + judge_line,
        "- Rule scorer: " + ("pass" if r["rule"]["rule_pass"] else "fail"),
        "- My one-sentence reason for the disagreement: TODO",
        "",
    ]
OUT.write_text("\n".join(lines) + "\n")
print("\n".join(lines[:26]))
print("...")
print("written to", OUT, "| disagreements:", sum(p[0] != p[1] for p in judge_pairs))
