"""Check BM25 locally, or explicitly collect up to --limit new attempts."""
import argparse
import fcntl
import hashlib
import json
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evalplatform import runner, store, suite
from evalplatform.schemas import RunRecord, TargetResult
from tools.baseline_current import CONFIG, FULL, RUN, initialize

NAME = "bm25_2623362"
DB = Path("runs/evaluations.sqlite")
WORKER = Path(__file__).resolve().with_name("e9_worker.py")
CANDIDATE = dict(CONFIG, rerank=False)


def metadata(db, rag):
    base = store.require_complete(db, RUN, baseline=True)
    if store.accepted(db) != RUN or base["target_config"] != CONFIG:
        raise ValueError("Check accepted baseline and configuration")
    if runner.git(rag, "rev-parse", "HEAD") != FULL or runner.git(
            rag, "status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Expected clean RAG checkout at " + FULL)
    fp = runner.fingerprint(rag)
    if base["code_fingerprint"] != fp:
        raise ValueError("RAG files differ from E6")
    return dict(run_id=NAME, cases="all", repeats=3, suite_version=base["suite_version"],
                suite_hash=base["suite_hash"], target_config=CANDIDATE, rag_commit=FULL,
                code_fingerprint=fp, retrieval="bm25", abstention="generator",
                worker_sha256=hashlib.sha256(WORKER.read_bytes()).hexdigest())


def pending(folder, meta):
    done, counts = set(), Counter()
    if folder.exists():
        if json.loads((folder / "meta.json").read_text()) != meta:
            raise ValueError("Candidate metadata changed")
        raw = (folder / "records.jsonl").read_bytes()
        if raw and not raw.endswith(b"\n"):
            raise ValueError("Inspect incomplete final record")
        with closing(store.connect(":memory:")) as db:
            store.ingest(db, folder)
            done.update(db.execute("SELECT case_id,rep FROM slots"))
            counts.update(db.execute("SELECT case_id,rep FROM attempts"))
    cases = suite.load("all")
    return [(c, rep, counts[c.id, rep]+1) for rep in range(3)
            for c in cases if (c.id, rep) not in done]


def receive(proc):
    line = proc.stdout.readline()
    if not line:
        raise ValueError("RAG worker stopped. Check its environment and dependencies.")
    return json.loads(line)


def collect(proc, jobs, folder, meta, live):
    ready = receive(proc)
    if ready["model"] != CONFIG["model"] or (live and not ready["key"]):
        raise ValueError("Check GROQ_MODEL and GROQ_API_KEY in the RAG environment")
    pacer = runner.Pacer(1, 38)
    for case, rep, attempt in jobs:
        if live:
            pacer.wait()
        start = time.monotonic()
        print(json.dumps(dict(question=case.question, live=live)), file=proc.stdin, flush=True)
        reply = receive(proc)
        elapsed = (time.monotonic()-start)*1000
        if not live:
            print("BM25 hits:", len(reply["ids"]), "| no generation requested")
            return
        data = reply["result"]
        delay = data.pop("retry_after", None)
        result = TargetResult(**data, client_latency_ms=elapsed)
        record = RunRecord(run_id=NAME, suite_version=meta["suite_version"],
                           suite_hash=meta["suite_hash"], target_config=CANDIDATE,
                           case_id=case.id, repeat_index=rep, attempt=attempt,
                           raw_output=result.answer, error=result.error,
                           latency_ms=elapsed, result=result)
        row = record.model_dump(mode="json")
        row.update(retrieved_ids=reply["ids"], retry_after=delay)
        if not folder.exists():
            initialize(folder, meta, [])
        with (folder / "records.jsonl").open("a") as log:
            print(json.dumps(row), file=log)
        print(case.id, "repeat", rep, "ok", result.ok, flush=True)
        if not result.ok:
            raise SystemExit(f"Stopped. HTTP {result.http_status}, {result.error}. "
                             f"Retry-After seconds: {delay}. Resume later.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--rag-dir", type=Path, default=Path.home() / "fastapi-docs-rag")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("Positive limit required")
    rag = args.rag_dir.resolve()
    folder = DB.parent / NAME
    with DB.open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with closing(sqlite3.connect(f"file:{DB}?mode=ro", uri=True)) as db:
            meta = metadata(db, rag)
        jobs = pending(folder, meta)
        print("BM25 pending:", len(jobs), flush=True)
        if not jobs:
            return
        with subprocess.Popen([rag / ".venv/bin/python", WORKER], cwd=rag,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
            collect(proc, jobs[:args.limit], folder, meta, args.run)
        if args.run:
            print("BM25 pending:", len(pending(folder, meta)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, KeyError) as exc:
        raise SystemExit(str(exc)) from None
