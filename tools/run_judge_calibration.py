import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evalplatform import judge, suite  # noqa: E402

SAMPLE = Path("calibration/sample.json")
OUT = Path("calibration/judge_labels.jsonl")
RUN = Path("runs/baseline/records.jsonl")

answers = {}
for line in open(RUN):
    try:
        r = json.loads(line)
    except ValueError:
        continue
    key = (r["case_id"], r["repeat_index"])
    if r["result"]["ok"] and key not in answers:
        answers[key] = r["result"]["answer"]

cases = {c.id: c for c in suite.load("tuning")}
main = [s for s in json.loads(SAMPLE.read_text()) if s["set"] == "main"]
done = set()
if OUT.exists():
    done = {json.loads(line)["label_id"] for line in open(OUT) if line.strip()}

failed = []
for item in main:
    if item["label_id"] in done:
        continue
    case = cases[item["case_id"]]
    lab = judge.judge(case, answers[(item["case_id"], item["repeat_index"])], "label-" + str(item["label_id"]))
    if lab is None:
        failed.append(item["label_id"])
        print(item["label_id"], "no parseable response")
    else:
        lab["label_id"] = item["label_id"]
        with open(OUT, "a") as fh:
            fh.write(json.dumps(lab) + "\n")
        print(item["label_id"], "judged")
    time.sleep(5)

total = sum(1 for _ in open(OUT)) if OUT.exists() else 0
print("judged", total, "of", len(main), "| failed this session:", failed)
