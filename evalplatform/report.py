"""Aggregate Markdown reports without raw prompts or model responses."""
import json
from statistics import mean

from evalplatform import store
from evalplatform.compare import compare, groups


def percent(value):
    return f"{float(value):.2%}"


def points(value):
    return f"{float(value)*100:.2f}"


def summary(db, name):
    meta, expected, complete = store.info(db, name)
    attempts = [json.loads(row[0]) for row in db.execute(
        "SELECT raw FROM attempts WHERE run=? ORDER BY seq", (name,))]
    times = [r["latency_ms"] for r in attempts if r.get("latency_ms") is not None]
    tokens = [r["prompt_tokens"]+r["completion_tokens"] for r in attempts
              if r.get("prompt_tokens") is not None and r.get("completion_tokens") is not None]
    failed = sum(not r["result"]["ok"] for r in attempts)
    lines = [f"## Run `{name}`", "",
             f"Successful slots **{complete}/{expected}** · {len(attempts)} attempts · {failed} failed attempts",
             "", f"Suite `{meta['suite_hash'][:12]}` · scorer `{store.scorer()[:12]}` · {meta['repeats']} repeats",
             "", "Target configuration", "", "~~~json", json.dumps(meta["target_config"], sort_keys=True), "~~~", ""]
    if meta.get("imported"):
        lines += [f"Includes {meta['imported']} imported slots. Repeats span sessions.", ""]
    if times:
        lines += [f"Recorded latency across {len(times)} attempts totals {sum(times)/1000:.2f} s "
                  f"and averages {mean(times):.1f} ms per attempt.", ""]
        if len(times) == len(attempts) and complete:
            lines += [f"Recorded time per successful slot (including logged failures) is {sum(times)/complete:.1f} ms.", ""]
    else:
        lines += ["Latency unavailable.", ""]
    if attempts and len(tokens) == len(attempts):
        lines += [f"Recorded tokens total {sum(tokens)} and average {mean(tokens):.1f} per attempt.", ""]
    else:
        lines += [f"Token total unavailable ({len(tokens)}/{len(attempts)} attempts metered).", ""]
    lines += ["Monetary cost unavailable. No pricing assumptions applied.", ""]
    if complete != expected:
        lines += ["**Incomplete.** No noise band or regression decision.", ""]
    return lines


def render(db, name, mode="status", split="tuning"):
    lines = [{"status": "# Run coverage", "compare": "# Regression comparison", "noise": "# Noise by category"}[mode], ""]
    if mode == "status":
        return "\n".join(lines + summary(db, name))
    lines += [f"**{split.capitalize()} split** · deterministic rules only. "
              "The judge remains advisory (v1 agreement 40%, κ 0.091, v2 70%, κ −0.091).", ""]
    if mode == "noise":
        stats = groups(db, name, split, True)
        lines += ["| Category | Repeat 0 | 1 | 2 | 3 | 4 | Range (pp) |",
                  "|---|---:|---:|---:|---:|---:|---:|"]
        for cat, s in sorted(stats.items()):
            lines.append("| " + " | ".join([cat, *map(percent, s["rates"]), points(s["band"])]) + " |")
        lines += ["", "The range is the maximum pass rate minus the minimum across five repeats.", ""]
    elif mode == "compare":
        rows = compare(db, name, split)
        lines += ["| Category | Baseline | Candidate | Δ (pp) | Band (pp) | Regression |",
                  "|---|---:|---:|---:|---:|---|"]
        for cat, row in rows.items():
            lines.append(f"| {cat} | {percent(row['before'])} | {percent(row['after'])} | "
                         f"{points(row['delta'])} | {points(row['band'])} | "
                         f"{'YES' if row['regression'] else 'No'} |")
        lines += ["", "A drop must exceed the baseline range in percentage points. "
                  "Rates are means across repeats. Decisions use unrounded values.",
                  "", "## Cases that lost a passing majority", "",
                  "Passing requires more than half of repeats. A tie fails this check.", ""]
        lines += [f"- {cat} — " + (", ".join(r["lost"]) or "none") for cat,r in rows.items()]
        lines += [""] + summary(db, store.accepted(db))
    else:
        raise ValueError("Unsupported report mode")
    return "\n".join(lines + summary(db, name))
