"""Exact category comparisons. Never pool the tuning and holdout sets."""
from collections import defaultdict
from fractions import Fraction
from statistics import mean

from evalplatform import store


def groups(db, name, split, baseline=False):
    meta = store.require_complete(db, name, baseline)
    rows = defaultdict(lambda: defaultdict(dict))
    for cat, case, rep, passed in db.execute(
            "SELECT category,case_id,rep,passed FROM slots WHERE run=? AND split=?", (name, split)):
        rows[cat][case][rep] = passed
    if not rows:
        raise ValueError("Unknown split")
    result = {}
    for cat, cases in rows.items():
        rates = [Fraction(sum(v[i] for v in cases.values()), len(cases))
                 for i in range(meta["repeats"])]
        result[cat] = dict(rates=rates, avg=mean(rates), band=max(rates)-min(rates),
                           majority={k: 2*sum(v.values()) > len(v) for k,v in cases.items()})
    return result


def compare(db, candidate, split="tuning"):
    base = store.accepted(db)
    if candidate == base:
        raise ValueError("Choose a different candidate")
    before = groups(db, base, split, True)
    after = groups(db, candidate, split)
    rows = {}
    for cat, b in sorted(before.items()):
        c = after[cat]
        delta = c["avg"] - b["avg"]
        lost = sorted(k for k, passed in b["majority"].items() if passed and not c["majority"][k])
        rows[cat] = dict(before=b["avg"], after=c["avg"], delta=delta, band=b["band"],
                         regression=-delta > b["band"], lost=lost)
    return rows
