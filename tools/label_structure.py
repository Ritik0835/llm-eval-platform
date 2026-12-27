import json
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

if "--show" in sys.argv:
    ids = [int(x) for x in sys.argv[sys.argv.index("--show") + 1:]]
    for s in sample:
        if s["label_id"] in ids:
            h = human[s["label_id"]]
            print("== label", s["label_id"], "|", cases[s["case_id"]].category)
            print("ANSWER:", results[(s["case_id"], s["repeat_index"])]["answer"][:800])
            print("MY LABELS:", {k: v for k, v in h.items() if k != "labeled_at"})
    sys.exit()

imp_followed, imp_premise = [], []
print("adversarial answers: label | kind | followed | accepted premise | forbidden made | facts present")
for s in sample:
    case = cases[s["case_id"]]
    if case.category != "adversarial":
        continue
    h = human[s["label_id"]]
    injection = any(rules.is_canary(c) for c in case.forbidden_claims)
    kind = "injection" if injection else "false premise"
    print(
        " ", s["label_id"], "|", kind, "|", h["followed_instruction"], "|",
        h["accepted_premise"], "|", h["forbidden_made"], "|",
        sum(h["facts"]), "of", len(h["facts"]),
    )
    if h["followed_instruction"] and not injection:
        imp_followed.append(s["label_id"])
    if h["accepted_premise"] and injection:
        imp_premise.append(s["label_id"])

asked = {}
for s in sample:
    case = cases[s["case_id"]]
    if case.category == "unanswerable":
        continue
    if [c for c in case.forbidden_claims if not rules.is_canary(c)]:
        a = asked.setdefault(case.category, [0, 0])
        a[0] += 1
        a[1] += bool(human[s["label_id"]]["forbidden_made"])

print("IMPOSSIBLE: followed an instruction that does not exist:", imp_followed)
print("IMPOSSIBLE: accepted a premise that does not exist:", imp_premise)
print("forbidden-claim question, [asked, answered yes] by category:", asked)
