import collections
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evalplatform import suite

SEED = 2026
QUOTA = {
    "answerable": 15,
    "multi-fact": 15,
    "adversarial": 15,
    "citation-required": 10,
    "unanswerable": 5,
}
OUT = Path("calibration/sample.json")

if OUT.exists():
    raise SystemExit("calibration/sample.json exists. The sample is frozen.")

cases = {c.id: c for c in suite.load("tuning")}
pool = collections.defaultdict(list)
seen = set()
for line in open("runs/baseline/records.jsonl"):
    try:
        r = json.loads(line)
    except ValueError:
        continue
    key = (r["case_id"], r["repeat_index"])
    if (
        r["repeat_index"] >= 1
        and r["result"]["ok"]
        and r["case_id"] in cases
        and key not in seen
    ):
        seen.add(key)
        pool[cases[r["case_id"]].category].append(key)

rng = random.Random(SEED)
picked = []
for cat, n in QUOTA.items():
    keys = sorted(pool[cat])
    if len(keys) < n:
        raise SystemExit("not enough answers in category " + cat)
    picked += rng.sample(keys, n)
rng.shuffle(picked)

out = [
    {"label_id": i + 1, "case_id": c, "repeat_index": r, "set": "main" if i < 40 else "reserve"}
    for i, (c, r) in enumerate(picked)
]
OUT.write_text(json.dumps(out, indent=2))
print("drew", len(out), "answers, seed", SEED)
for part in ("main", "reserve"):
    cats = collections.Counter(cases[o["case_id"]].category for o in out if o["set"] == part)
    print(part, dict(cats))
