"""Generate E9 reports from complete local snapshots only."""
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evalplatform import compare, report, store
from tools.e9_bm25 import CANDIDATE, CONFIG, DB, NAME, RUN


def render(db, split):
    a = store.require_complete(db, RUN, True)
    b = store.require_complete(db, NAME)
    if (store.accepted(db) != RUN or a["target_config"] != CONFIG
            or b["target_config"] != CANDIDATE or b["repeats"] != 3
            or b["retrieval"] != "bm25" or b["abstention"] != "generator"
            or a["code_fingerprint"] != b["code_fingerprint"]):
        raise ValueError("Expected frozen E9 configurations")
    before = compare.groups(db, RUN, split, True)
    after = compare.groups(db, NAME, split)
    votes = Counter(k for k, in db.execute(
        "SELECT case_id FROM slots WHERE run=? AND split=? AND rep<3 AND passed=1",
        (RUN, split)))
    lines = [f"# E9 · {split}", "",
             "A uses hybrid retrieval, reranking and a refusal threshold. "
             "B uses BM25 and generator-only refusal. Both use eight passages.",
             "A reuses repeats 0–2 chosen after viewing E6 tuning scores. "
             "B uses three new repeats. Sessions differ. Only rule scores count.", "",
             "| Category | A (3) | B (3) | B − A (pp) | A range (5, pp) | Lost majority | Gained majority |",
             "|---|---:|---:|---:|---:|---|---|"]
    for cat, old in sorted(before.items()):
        new = after[cat]
        x, y = mean(old["rates"][:3]), new["avg"]
        lost = sorted(k for k, passed in new["majority"].items() if votes[k] >= 2 and not passed)
        gained = sorted(k for k, passed in new["majority"].items() if votes[k] < 2 and passed)
        lines.append(f"| {cat} | {report.percent(x)} | {report.percent(y)} | "
                     f"{report.points(y-x)} | {report.points(old['band'])} | "
                     f"{', '.join(lost) or '—'} | {', '.join(gained) or '—'} |")
    lines += ["", "Majority means at least two passes in three. The table above is descriptive.",
              "The E7 decision below compares all five A repeats with three B repeats. "
              "Transport differs, so timings cannot establish a speedup.", "",
              report.render(db, NAME, "compare", split)]
    return "\n".join(lines)


if __name__ == "__main__":
    with closing(store.connect(DB)) as db:
        store.ingest(db, DB.parent / NAME)
        outputs = {s: render(db, s) for s in ("tuning", "holdout")}
    Path("reports").mkdir(exist_ok=True)
    for split, content in outputs.items():
        path = Path(f"reports/e9_{split}.md")
        path.write_text(content.rstrip()+"\n", encoding="utf-8")
        print(path)
