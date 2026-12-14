import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evalplatform.schemas import Case

CHUNKS = Path.home() / "fastapi-docs-rag" / "data" / "chunks.jsonl"
keys = {json.loads(line)["section_key"] for line in open(CHUNKS) if line.strip()}


def load(path):
    return [Case(**json.loads(line)) for line in open(path) if line.strip()]


tune = load("suite/v1/cases.jsonl")
hold = load("suite/holdout/cases.jsonl")
allc = tune + hold
problems = 0

ids = [c.id for c in allc]
dup = [i for i, n in collections.Counter(ids).items() if n > 1]
if dup:
    print("DUPLICATE IDS:", dup)
    problems += 1

qs = [c.question.strip().lower() for c in allc]
dupq = [q for q, n in collections.Counter(qs).items() if n > 1]
if dupq:
    print("DUPLICATE QUESTIONS:", dupq)
    problems += 1

for c in allc:
    for s in c.gold_sections:
        if s not in keys:
            print("UNKNOWN SECTION:", c.id, s)
            problems += 1
    if not c.notes.strip():
        print("EMPTY NOTE:", c.id)
        problems += 1
    if c.category in ("answerable", "citation-required", "adversarial", "multi-fact") and not c.gold_sections:
        print("NO GOLD SECTION:", c.id)
        problems += 1
    if c.category == "answerable" and len(c.required_facts) != 1:
        print("ANSWERABLE WITH", len(c.required_facts), "FACTS:", c.id)
        problems += 1
    if c.category == "multi-fact" and len(c.required_facts) < 2:
        print("MULTI-FACT WITH", len(c.required_facts), "FACT:", c.id)
        problems += 1
    if c.category == "unanswerable" and c.required_facts:
        print("UNANSWERABLE WITH FACTS:", c.id)
        problems += 1
    for f in c.required_facts:
        if not f.aliases:
            print("NO ALIASES:", c.id, f.fact[:50])
            problems += 1

tune_sections = {s for c in tune for s in c.gold_sections}
for c in hold:
    shared = [s for s in c.gold_sections if s in tune_sections]
    if shared:
        print("HOLDOUT SHARES A SECTION WITH THE TUNING SIDE:", c.id, shared)
        problems += 1

print()
print("tuning:", len(tune), dict(collections.Counter(c.category for c in tune)))
print("holdout:", len(hold), dict(collections.Counter(c.category for c in hold)))
print("difficulty:", dict(collections.Counter(c.difficulty for c in allc)))
print("PROBLEMS:", problems)

