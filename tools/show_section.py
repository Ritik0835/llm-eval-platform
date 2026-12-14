import json
import sys
from pathlib import Path

CHUNKS = Path.home() / "fastapi-docs-rag" / "data" / "chunks.jsonl"
pattern = sys.argv[1]

for line in open(CHUNKS):
    c = json.loads(line)
    if pattern in c["section_key"]:
        print("---", c["section_key"])
        print(c["text"])
        print()
