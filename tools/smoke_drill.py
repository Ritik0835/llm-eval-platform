"""Exercise a real CLI failure and restore a temporary replay copy."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def remove_citations(source):
    records = [json.loads(line) for line in source.splitlines()]
    for record in records:
        if record["case_id"].startswith("cite-"):
            result = record["result"]
            result["citations"] = []
            result["citations_failed"] = True
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("runs/smoke-drill"))
    args = p.parse_args()
    source = Path("smoke/recordings.jsonl").read_text()
    with tempfile.TemporaryDirectory() as folder:
        replay = Path(folder) / "replay.jsonl"
        for stage, content, expected in [("removed", remove_citations(source), 1),
                                         ("restored", source, 0)]:
            replay.write_text(content)
            path = args.out / f"citations_{stage}.md"
            command = [sys.executable, "-m", "evalplatform.gate", "--replay", str(replay),
                       "--report", str(path)]
            result = subprocess.run(command, capture_output=True, text=True)
            if result.returncode != expected or not path.exists():
                raise SystemExit(f"Unexpected {stage} result: {result.returncode}\n{result.stderr}")
            report = path.read_text()
            if stage == "removed" and ("citation_valid" not in report or "cite-002" not in report):
                raise SystemExit("Expected citation loss was not detected")
            path.write_text(f"Local replay drill · citation data {stage} · exit {expected}\n\n" + report)
            print(f"{stage}: expected exit {expected}, got {result.returncode} | {path}")


if __name__ == "__main__":
    main()
