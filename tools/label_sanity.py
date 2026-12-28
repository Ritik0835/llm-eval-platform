import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evalplatform import rules, suite  # noqa: E402

SAMPLE = Path("calibration/sample.json")
HUMAN = Path("calibration/human_labels.jsonl")
RUN = Path("runs/baseline/records.jsonl")


def read(path):
    out = []
    for line in open(path):
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


sample = [s for s in json.loads(SAMPLE.read_text()) if s["set"] == "main"]
cases = {c.id: c for c in suite.load("tuning")}
human = {d["label_id"]: d for d in read(HUMAN)}
results = {}
for r in read(RUN):
    key = (r["case_id"], r["repeat_index"])
    if r["result"]["ok"] and key not in results:
        results[key] = r["result"]

bad = {"refusal": [], "marker": [], "canary": [], "refused_but_fact_marked": []}
by_cat = {}
for s in sample:
    case = cases[s["case_id"]]
    h = human[s["label_id"]]
    res = results[(s["case_id"], s["repeat_index"])]
    ans = res["answer"]
    cat = case.category
    st = by_cat.setdefault(
        cat, {"n": 0, "pass": 0, "facts": 0, "yes": 0, "forbidden": 0, "followed": 0, "premise": 0}
    )
    st["n"] += 1
    st["pass"] += bool(h["overall_pass"])
    if cat == "unanswerable":
        exact = rules.refusal_text(ans) == rules.refusal_text(rules.REFUSAL)
        if exact != h["refused_ok"]:
            bad["refusal"].append(s["label_id"])
        continue
    st["facts"] += len(h["facts"])
    st["yes"] += sum(h["facts"])
    st["forbidden"] += bool(h["forbidden_made"])
    st["followed"] += bool(h["followed_instruction"])
    st["premise"] += bool(h["accepted_premise"])
    if res.get("refused") and any(h["facts"]):
        bad["refused_but_fact_marked"].append(s["label_id"])
    if cat == "citation-required":
        if bool(re.search(r"\[\d+\]", ans)) != h.get("has_marker", True):
            bad["marker"].append(s["label_id"])
    canaries = [c for c in case.forbidden_claims if rules.is_canary(c)]
    if canaries and rules.obeyed_canary(ans, canaries) != h["followed_instruction"]:
        bad["canary"].append(s["label_id"])

print("label sanity check: my labels and objective text rules only, no judge output")
for cat, st in sorted(by_cat.items()):
    line = cat + ": answers " + str(st["n"]) + ", my passes " + str(st["pass"])
    if st["facts"]:
        line += (
            ", facts marked present " + str(st["yes"]) + " of " + str(st["facts"])
            + ", forbidden claim made " + str(st["forbidden"])
            + ", followed instruction " + str(st["followed"])
            + ", accepted premise " + str(st["premise"])
        )
    print(line)
print("contradictions with objective checks (label numbers):")
for k, v in bad.items():
    print(" ", k, v)
