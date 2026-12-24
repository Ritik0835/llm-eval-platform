import argparse
import collections
import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from evalplatform import suite
from evalplatform.schemas import RunRecord, TargetConfig
from targets import rag_adapter

RUNS = Path("runs")
WARMUP_QUESTION = "What are good knitting patterns for beginners?"


class Pacer:
    """Keeps calls under a per-minute and a per-hour limit."""

    def __init__(self, per_minute, per_hour):
        self.per_minute = per_minute
        self.per_hour = per_hour
        self.times = collections.deque()

    def wait(self):
        while True:
            now = time.monotonic()
            while self.times and now - self.times[0] > 3600:
                self.times.popleft()
            recent = [t for t in self.times if now - t < 60]
            if len(recent) >= self.per_minute:
                delay = 60 - (now - recent[0]) + 0.5
            elif len(self.times) >= self.per_hour:
                delay = 3600 - (now - self.times[0]) + 0.5
            else:
                break
            print("  pacing: waiting", round(delay), "s")
            time.sleep(delay)
        self.times.append(time.monotonic())


def git(rag_dir, *args):
    out = subprocess.run(
        ["git", "-C", str(rag_dir), *args], capture_output=True, text=True
    )
    return out.stdout.strip()

def fingerprint(rag_dir):
    """Hash of the answering code, requirements and index files."""
    root = Path(rag_dir)
    files = sorted(root.glob("src/*.py")) + [root / "requirements.txt"]
    files += [root / "data" / n for n in ("chunks.jsonl", "embedding_ids.json", "embeddings.npy")]
    h = hashlib.sha256()
    for f in files:
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def find_amendment(run_dir, commit):
    path = run_dir / "amendments.jsonl"
    if not path.exists():
        return None
    for line in open(path):
        if line.strip():
            a = json.loads(line)
            if a.get("accepts_commit") == commit:
                return a
    return None


def read_records(path):
    if not path.exists():
        return []
    return [RunRecord(**json.loads(line)) for line in open(path) if line.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--cases", default="all", choices=["tuning", "holdout", "all"])
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--per-minute", type=int, default=2)
    ap.add_argument("--per-hour", type=int, default=38)
    ap.add_argument("--max-attempts", type=int, default=3)
    ap.add_argument("--stop-after", type=int, default=3)
    ap.add_argument("--cooldown", type=int, default=600)
    ap.add_argument("--max-cooldowns", type=int, default=3)
    ap.add_argument("--rag-dir", default=str(Path.home() / "fastapi-docs-rag"))
    ap.add_argument("--model", default="openai/gpt-oss-120b")
    ap.add_argument("--chunk-size", type=int, default=400)
    ap.add_argument("--top-k", type=int, default=8)
    ap.add_argument("--no-rerank", action="store_true")
    ap.add_argument("--prompt-version", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    version, suite_hash = suite.verify()
    cases = suite.load(args.cases)
    if args.limit:
        cases = cases[: args.limit]

    commit = git(args.rag_dir, "rev-parse", "--short", "HEAD")
    dirty = bool(git(args.rag_dir, "status", "--porcelain", "--untracked-files=no"))
    fp = fingerprint(args.rag_dir)
    if dirty:
        print("WARNING: the RAG repo has uncommitted changes to tracked files.")
    config = TargetConfig(
        model=args.model,
        chunk_size=args.chunk_size,
        top_k=args.top_k,
        prompt_version=args.prompt_version or ("rag@" + commit),
        rerank=not args.no_rerank,
    )

    run_dir = RUNS / args.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    meta_path = run_dir / "meta.json"
    if meta_path.exists():
        old = json.loads(meta_path.read_text())
        if old["suite_hash"] != suite_hash:
            raise SystemExit("This run used a different suite. Use a new run id.")
        if old["rag_commit"] != commit:
            am = find_amendment(run_dir, commit)
            if am is None:
                raise SystemExit("This run used RAG commit " + old["rag_commit"] + ". Add an amendment or use a new run id.")
            if am.get("code_fingerprint") and am["code_fingerprint"] != fp:
                raise SystemExit("The RAG code or data differs from the amendment fingerprint.")
        if old.get("code_fingerprint") and old["code_fingerprint"] != fp:
            raise SystemExit("The RAG code or data changed since this run started. Use a new run id.")
    else:
        meta = {
            "run_id": args.run_id,
            "started": datetime.now(timezone.utc).isoformat(),
            "suite_version": version,
            "suite_hash": suite_hash,
            "cases": args.cases,
            "repeats": args.repeats,
            "target_config": config.model_dump(),
            "rag_commit": commit,
            "rag_dirty": dirty,
            "rag_url": rag_adapter.BASE_URL,
            "code_fingerprint": fp,
        }
        meta_path.write_text(json.dumps(meta, indent=2))

    records_path = run_dir / "records.jsonl"
    existing = read_records(records_path)
    ok_done = {(r.case_id, r.repeat_index) for r in existing if r.result and r.result.ok}
    attempts = collections.Counter((r.case_id, r.repeat_index) for r in existing)

    todo = [
        (rep, case)
        for rep in range(args.repeats)
        for case in cases
        if (case.id, rep) not in ok_done
    ]
    if not todo:
        print("Nothing to do: every call in this run already succeeded.")
        return
    print("run", args.run_id, "| suite", version, suite_hash[:12], "| rag", commit)
    print(len(todo), "calls to make,", len(ok_done), "already done")
    if args.dry_run:
        return

    pacer = Pacer(args.per_minute, args.per_hour)
    client = httpx.Client(timeout=rag_adapter.TIMEOUT)
    pacer.wait()
    warm = rag_adapter.ask(WARMUP_QUESTION, client)
    print("warm-up:", "ok" if warm.ok else "failed: " + str(warm.error)[:80])
    if not warm.ok and warm.http_status is None:
        raise SystemExit("The target is not reachable at " + rag_adapter.BASE_URL + ". Start it first.")

    ok_n = fail_n = in_row = cooldowns = 0
    try:
        for i, (rep, case) in enumerate(todo, 1):
            key = (case.id, rep)
            result = None
            for attempt in range(1, args.max_attempts + 1):
                pacer.wait()
                result = rag_adapter.ask(case.question, client)
                attempts[key] += 1
                rec = RunRecord(
                    run_id=args.run_id,
                    suite_version=version,
                    suite_hash=suite_hash,
                    target_config=config,
                    case_id=case.id,
                    repeat_index=rep,
                    raw_output=result.answer,
                    error=result.error,
                    latency_ms=result.client_latency_ms,
                    attempt=attempts[key],
                    result=result,
                )
                with open(records_path, "a") as fh:
                    fh.write(rec.model_dump_json() + "\n")
                if result.ok:
                    break
                if attempt < args.max_attempts:
                    wait = 60 * attempt
                    print("  failed (", result.http_status, "), retrying in", wait, "s")
                    time.sleep(wait)
            if result.ok:
                ok_n += 1
                in_row = 0
                cooldowns = 0
            else:
                fail_n += 1
                in_row += 1
            print(
                f"[{i}/{len(todo)}] rep {rep} {case.id} ok={result.ok} "
                f"refused={result.refused} {result.client_latency_ms} ms"
            )
            if in_row >= args.stop_after:
                cooldowns += 1
                if cooldowns > args.max_cooldowns:
                    print("Stopping:", args.max_cooldowns, "cool-downs without a success. Likely the daily cap.")
                    print("Run the same command again later to resume.")
                    break
                print("  cooling down", args.cooldown, "s after", in_row, "failed cases in a row (", cooldowns, "of", args.max_cooldowns, ")")
                time.sleep(args.cooldown)
                in_row = 0
    except KeyboardInterrupt:
        print("Interrupted. Everything so far is saved; rerun to resume.")
    print("done this session:", ok_n, "ok,", fail_n, "failed. Records:", records_path)


if __name__ == "__main__":
    main()
