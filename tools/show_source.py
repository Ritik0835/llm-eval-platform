import json
import sys
from pathlib import Path

DATA = Path.home() / "fastapi-docs-rag" / "data"
FILES = {
    "syn": ("synthetic", "synthetic.jsonl"),
    "hard": ("hard", "hard.jsonl"),
    "unans": ("unanswerable", "unanswerable.jsonl"),
}

sid = sys.argv[1]
group, fname = FILES[sid.split("-")[0]]
split = json.load(open(DATA / "eval" / "split.json"))[group]
side = "dev" if sid in split["dev"] else "test" if sid in split["test"] else "unknown"

rows = [json.loads(line) for line in open(DATA / "eval" / fname) if line.strip()]
row = next(r for r in rows if r["id"] == sid)

keys = row.get("gold_sections") or ([row["section_key"]] if "section_key" in row else [])
print(f"{sid} [{side}]")
print("Q:", row["question"])
print("ANSWER KEY:", row.get("answer_key"))
print("SECTIONS:", keys)
print()
for line in open(DATA / "chunks.jsonl"):
    c = json.loads(line)
    if c["section_key"] in keys:
        print("---", c["section_key"])
        print(c["text"])
        print()
