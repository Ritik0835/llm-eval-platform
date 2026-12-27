"""Inspect by default. Explicit --run snapshots the baseline before resuming."""
import argparse
import collections
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evalplatform import runner, suite
from tools.baseline_coverage import coverage

ROOT = Path("runs/baseline")
SNAPSHOT = Path("runs/baseline_before_e6")


def summary(rows, ids, fingerprint):
    attempts, ok, failed, missing = coverage(rows, ids, fingerprint)
    latest = {(r["case_id"], r["repeat_index"]): r["result"]["http_status"] for r in rows}
    print("Attempts:", attempts, "| successful:", len(ok), "| failed only:", len(failed),
          "| never attempted:", len(missing))
    print("Last HTTP status for failed slots:", dict(collections.Counter(latest[k] for k in failed)))
    print("Successful responses by prompt version:", dict(collections.Counter(
        r["target_config"]["prompt_version"] for r in rows if r["result"]["ok"])))
    if missing:
        raise SystemExit("Unexpected unattempted slots. Check the original run.")
    return len(failed)


def snapshot(root, dest):
    names = ["meta.json", "records.jsonl", "amendments.jsonl"]
    if not dest.exists():
        dest.mkdir()
        for name in names:
            if (root / name).exists():
                shutil.copy2(root / name, dest / name)
    for name in names:
        src, old = root / name, dest / name
        if not src.exists() and not old.exists():
            continue
        if not old.exists() or not src.exists():
            raise SystemExit("Incomplete snapshot or changed metadata. Inspect before resuming.")
        data = old.read_bytes()
        current = src.read_bytes()
        if not data or (not current.startswith(data) if name == "records.jsonl" else current != data):
            raise SystemExit("Snapshot mismatch. Preserve both copies and inspect.")


def preflight(root, rag, rows, fingerprint):
    meta = json.loads((root / "meta.json").read_text())
    head = runner.git(rag, "rev-parse", "--short", "HEAD")
    if not head:
        raise SystemExit("Cannot identify local RAG commit.")
    print("Original RAG:", meta["rag_commit"], "| current RAG:", head)
    if runner.git(rag, "status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Tracked RAG files changed. Inspect git diff in the RAG repo.")
    if (meta["suite_hash"] != fingerprint or meta["run_id"] != "baseline"
            or meta["repeats"] != 5 or meta["cases"] != "all"):
        raise SystemExit("Baseline metadata differs from expected five-pass design.")
    if meta["rag_url"].rstrip("/") != runner.rag_adapter.BASE_URL.rstrip("/"):
        raise SystemExit("EVAL_TARGET_URL differs from the original endpoint.")
    cfg = dict(meta["target_config"])
    cfg.pop("prompt_version")
    if cfg != dict(model="openai/gpt-oss-120b", chunk_size=400, top_k=8, rerank=True):
        raise SystemExit("Target differs from runner defaults.")
    commits = {meta["rag_commit"], head}
    for row in rows:
        actual = dict(row["target_config"])
        prompt = actual.pop("prompt_version")
        if actual != cfg or not prompt.startswith("rag@"):
            raise SystemExit("Unexpected target configuration in records.")
        commits.add(prompt[4:])
    fp = runner.fingerprint(rag)
    original = meta.get("code_fingerprint")
    print("Original fingerprint:", "missing" if not original else "matches" if fp == original else "DIFFERS")
    for commit in sorted(commits - {meta["rag_commit"]}):
        amendment = runner.find_amendment(root, commit)
        print("Amendment for", commit, ":", "found" if amendment else "missing")
        if not amendment:
            raise SystemExit("Review RAG commit history before combining revisions.")
        if amendment.get("code_fingerprint") and amendment["code_fingerprint"] != fp:
            raise SystemExit("Amendment fingerprint mismatch.")
        if not amendment.get("code_fingerprint"):
            raise SystemExit("Cannot verify the amended revision from its metadata.")
    if not original or original != fp:
        raise SystemExit("Original code/data equivalence unverified. Inspect metadata before retrying.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", action="store_true")
    p.add_argument("--rag-dir", type=Path, default=Path.home() / "fastapi-docs-rag")
    args = p.parse_args()
    _, fingerprint = suite.verify()
    path = ROOT / "records.jsonl"
    if not path.read_bytes().endswith(b"\n"):
        raise SystemExit("Inspect the final JSONL line before appending.")
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if not summary(rows, {c.id for c in suite.load("all")}, fingerprint):
        return
    preflight(ROOT, args.rag_dir, rows, fingerprint)
    cmd = [sys.executable, "-m", "evalplatform.runner", "--run-id", "baseline",
           "--cases", "all", "--repeats", "5", "--rag-dir", str(args.rag_dir),
           "--max-attempts", "1", "--stop-after", "3", "--max-cooldowns", "0"]
    subprocess.run(cmd + ["--dry-run"], check=True)
    if args.run:
        snapshot(ROOT, SNAPSHOT)
        print("Snapshot verified. Starting paced recovery.", flush=True)
        subprocess.run(cmd, check=True)
    else:
        print("Preflight passed. No requests made.")


if __name__ == "__main__":
    main()
