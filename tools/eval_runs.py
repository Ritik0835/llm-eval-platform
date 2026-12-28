"""Offline E6/E7 commands. Run from the repository root."""
import argparse
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evalplatform import report, rules, store, suite


def fixture(root, name, repeats, broken=False):
    """Synthetic rule fixtures, never predictions. No holdout answer text used."""
    version, fingerprint = suite.verify()
    folder = root / name
    folder.mkdir()
    cfg = dict(model="synthetic", chunk_size=None, top_k=8, prompt_version=name, rerank=False)
    common = dict(run_id=name, suite_version=version, suite_hash=fingerprint, target_config=cfg)
    (folder / "meta.json").write_text(json.dumps(dict(common, cases="all", repeats=repeats)))
    with (folder / "records.jsonl").open("w") as stream:
        for case_id, (split, case) in store.catalog().items():
            for rep in range(repeats):
                refuse = case.expected_behavior == "refuse"
                # Simulate one unstable citation case and a candidate citation outage.
                missing = (split == "tuning" and case.category == "citation-required"
                           and (broken or (case.id == "cite-004" and rep == 0)))
                answer = rules.REFUSAL if refuse else " ".join(f.fact for f in case.required_facts)
                citations = []
                if not missing and not refuse and case.gold_sections:
                    path, _, heading = case.gold_sections[0].partition(" :: ")
                    citations = [dict(chunk_id="fixture", source_path=path, heading_path=heading)]
                result = dict(ok=True, answer=answer, refused=refuse, citations=citations,
                              citations_failed=missing, client_latency_ms=10)
                print(json.dumps(dict(common, case_id=case_id, repeat_index=rep, latency_ms=10,
                                      raw_output=answer, result=result)), file=stream)
    return folder


def demo():
    with tempfile.TemporaryDirectory() as tmp, closing(store.connect(":memory:")) as db:
        base = store.ingest(db, fixture(Path(tmp), "synthetic_base", 5))
        candidate = store.ingest(db, fixture(Path(tmp), "synthetic_candidate", 3, True))
        store.accept(db, base)
        return "**Synthetic demonstration only. No live evaluation.**\n\n" + report.render(
            db, candidate, "compare")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["demo", "import", "status", "noise", "accept", "compare"])
    p.add_argument("run", nargs="?", help="folder for import, otherwise stored run ID")
    p.add_argument("--db", type=Path, default=Path("runs/evaluations.sqlite"))
    p.add_argument("--split", choices=["tuning", "holdout"], default="tuning")
    args = p.parse_args()
    if args.command == "demo":
        print(demo())
        return
    if not args.run:
        p.error("Provide the run folder or ID")
    with closing(store.connect(args.db)) as db:
        if args.command == "import":
            name = store.ingest(db, args.run)
            print(report.render(db, name))
        elif args.command == "accept":
            store.accept(db, args.run)
            print("Accepted baseline:", args.run)
        else:
            print(report.render(db, args.run, args.command, args.split))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError) as exc:
        raise SystemExit(f"Cannot complete command: {exc}") from None
