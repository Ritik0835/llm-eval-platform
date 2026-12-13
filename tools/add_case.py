import argparse
import json
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evalplatform.schemas import Case

CHUNKS = Path.home() / "fastapi-docs-rag" / "data" / "chunks.jsonl"
V1 = Path("suite/v1/cases.jsonl")
HOLD = Path("suite/holdout/cases.jsonl")

p = argparse.ArgumentParser()
p.add_argument("--id", required=True)
p.add_argument("--cat", required=True)
p.add_argument("--q", required=True)
p.add_argument("--fact", action="append", default=[], help="fact|alias1|alias2")
p.add_argument("--forbid", action="append", default=[])
p.add_argument("--section", action="append", default=[])
p.add_argument("--diff", required=True)
p.add_argument("--note", required=True)
p.add_argument("--holdout", action="store_true")
a = p.parse_args()

keys = {json.loads(line)["section_key"] for line in open(CHUNKS) if line.strip()}
for s in a.section:
    if s not in keys:
        raise SystemExit(f"Unknown section key: {s}")

used = set()
for f in (V1, HOLD):
    if f.exists():
        used |= {json.loads(line)["id"] for line in open(f) if line.strip()}
if a.id in used:
    raise SystemExit(f"Id already used: {a.id}")

facts = []
for item in a.fact:
    parts = [x.strip() for x in item.split("|")]
    facts.append({"fact": parts[0], "aliases": parts[1:]})

case = Case(
    id=a.id,
    category=a.cat,
    question=a.q,
    required_facts=facts,
    forbidden_claims=a.forbid,
    expected_behavior="refuse" if a.cat == "unanswerable" else "answer",
    gold_sections=a.section,
    difficulty=a.diff,
    notes=a.note,
)
out = HOLD if a.holdout else V1
with open(out, "a") as fh:
    fh.write(json.dumps(case.model_dump(), ensure_ascii=False) + "\n")
print("added", a.id, "->", out, "| total", sum(1 for _ in open(out)))
