"""Build a derived E6 baseline from the amended revision. Default is read-only."""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evalplatform import runner, suite
from tools.baseline_coverage import coverage

REV = "2623362"
FULL = "2623362a9a26827334acfb3ce7411141a5cc047e"
RUN = "baseline_2623362"
CONFIG = dict(model="openai/gpt-oss-120b", chunk_size=400, top_k=8,
              prompt_version="rag@" + REV, rerank=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select(source, ids, fingerprint):
    rows = [json.loads(line) for line in source.read_text().splitlines() if line.strip()]
    coverage(rows, ids, fingerprint)
    selected = {}
    for line, row in enumerate(rows, 1):
        slot = row["case_id"], row["repeat_index"]
        if row["target_config"] == CONFIG and row["result"]["ok"] and slot not in selected:
            selected[slot] = dict(row, run_id=RUN, source_run_id="baseline",
                                  source_record_number=line)
    return list(selected.values())


def verify(root, rag, fingerprint):
    meta = json.loads((root / "meta.json").read_text())
    if (meta["run_id"], meta["suite_hash"], meta["cases"], meta["repeats"]) != (
            "baseline", fingerprint, "all", 5):
        raise SystemExit("Unexpected source metadata")
    if meta["rag_url"].rstrip("/") != runner.rag_adapter.BASE_URL.rstrip("/"):
        raise SystemExit("Check EVAL_TARGET_URL against the original RAG endpoint")
    if runner.git(rag, "rev-parse", "HEAD") != FULL:
        raise SystemExit("Expected RAG revision " + FULL)
    if runner.git(rag, "status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Inspect tracked changes in the RAG repository first")
    amendment = runner.find_amendment(root, REV)
    fp = runner.fingerprint(rag)
    if not amendment or amendment.get("code_fingerprint") != fp:
        raise SystemExit("Current RAG fingerprint does not match the recorded amendment")
    return fp


def initialize(dest, meta, seed):
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp)
        (folder / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
        (folder / "records.jsonl").write_text("".join(json.dumps(row) + "\n" for row in seed))
        folder.rename(dest)


def status(dest, meta, seed, ids):
    rows = seed
    if dest.exists():
        if json.loads((dest / "meta.json").read_text()) != meta:
            raise SystemExit("Derived metadata or source changed. Inspect before resuming.")
        raw = (dest / "records.jsonl").read_text()
        if raw and not raw.endswith("\n"):
            raise SystemExit("Inspect incomplete final line before resuming.")
        rows = [json.loads(line) for line in raw.splitlines()]
        if rows[:len(seed)] != seed:
            raise SystemExit("Imported records changed")
    done = set()
    for r in rows:
        if (r["run_id"] != RUN or r["target_config"] != CONFIG
                or r["suite_hash"] != meta["suite_hash"] or r["case_id"] not in ids
                or r["repeat_index"] not in range(5)):
            raise SystemExit("Unexpected derived record")
        if r["result"]["ok"]:
            done.add((r["case_id"], r["repeat_index"]))
    counts = Counter(rep for _, rep in done)
    pending = len(ids)*5 - len(done)
    print("Imported:", len(seed), "| complete:", len(done), "| pending:", pending)
    print("Successful by repeat:", [counts[i] for i in range(5)], flush=True)
    return pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--rag-dir", type=Path, default=Path.home() / "fastapi-docs-rag")
    args = parser.parse_args()
    version, fingerprint = suite.verify()
    ids = {c.id for c in suite.load("all")}
    root, dest = runner.RUNS / "baseline", runner.RUNS / RUN
    source = root / "records.jsonl"
    fp = verify(root, args.rag_dir, fingerprint)
    seed = select(source, ids, fingerprint)
    if len(seed) != 298:
        raise SystemExit(f"Expected 298 matching responses, found {len(seed)}. Inspect source.")
    meta = dict(run_id=RUN, cases="all", repeats=5, suite_version=version,
                suite_hash=fingerprint, target_config=CONFIG, rag_commit=REV,
                rag_dirty=False, rag_url=runner.rag_adapter.BASE_URL, code_fingerprint=fp,
                source_sha256=digest(source), imported=len(seed), source_run="baseline",
                source_amendments_sha256=digest(root / "amendments.jsonl"))
    if not status(dest, meta, seed, ids):
        return
    if not args.run:
        print("Preflight passed. No files written or API calls made.")
        return
    if not dest.exists():
        initialize(dest, meta, seed)
    subprocess.run([sys.executable, "-m", "evalplatform.runner", "--run-id", RUN,
                    "--rag-dir", str(args.rag_dir), "--cases", "all", "--repeats", "5",
                    "--prompt-version", CONFIG["prompt_version"], "--max-attempts", "1",
                    "--stop-after", "3", "--max-cooldowns", "0"], check=True)
    status(dest, meta, seed, ids)


if __name__ == "__main__":
    main()
