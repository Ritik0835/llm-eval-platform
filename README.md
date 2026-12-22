# LLM Evaluation and Regression-Testing Platform

A test harness that answers one question: **after I change a prompt, a model or a retrieval setting, did my LLM application get better or worse, and is the change bigger than normal run-to-run noise?**

> **Status: work in progress.** The suite, the runner and the rule scorer are built. The judge calibration, noise band, CI gate and comparison results are planned and are not claimed here until they are measured. See the status table below.

## The problem

LLM applications change often and fail quietly. Spot-checking a few questions cannot tell a real regression from ordinary variation, and an LLM judge that nobody measured is just another opinion. This project builds the measurement: a fixed, versioned test suite, repeated runs, scorers whose accuracy is measured against human labels, and a rule that a drop only counts as a regression if it is larger than the measured noise.

## Design

```
versioned test suite (frozen, SHA-256 hashed)
  -> runner: calls the target endpoint, N repeats per case, saves every raw output
  -> scorers: rules (format, refusal, citations, facts, injection canary) + LLM judge
  -> results store -> comparator using the measured noise band
  -> markdown reports -> CI gate (smoke subset, no paid calls)
```

Not in scope for version 1: a web dashboard, multiple apps, automatic prompt tuning. Those were rejected on purpose and the reasons are in `docs/decisions.md`.

## What exists today

- **Test suite v1.0, frozen.** 100 cases in five categories: answerable (50), unanswerable (15), multi-fact (15), citation-required (10), adversarial (10, false premises and hidden instructions). 80 cases are for tuning and 20 are a holdout that is reported separately. The hash is in `suite/v1/SUITE_HASH.txt`, and any edit means version 1.1.
- **Every case was checked by hand** against the documentation text, and every gold section is audited by `tools/audit_suite.py`.
- **A runner** that calls the target's `POST /ask`, repeats each case, paces calls under rate limits, records every attempt including failures, resumes after an interruption, and refuses to continue if the suite hash or the target's code changed unless a documented amendment exists.
- **A rule scorer** with unit tests: format, exact refusal sentence, citation validity, gold-section citation, required facts by token overlap, and a check for obeyed prompt injections.
- **A decision log** (`docs/decisions.md`) where thresholds and methods were written before any scores existed.

## First target and judge

The first target is my own RAG application over the FastAPI documentation (hybrid retrieval, a reranker, and a Groq `openai/gpt-oss-120b` generator). The judge will be a Google Gemini model, deliberately a different provider from the generator.

## Status

| Part | State |
|---|---|
| Frozen 100-case suite with holdout | done |
| Runner with pacing, retries and resume | done |
| Rule scorer with unit tests | done |
| Judge calibration: 40 blind human labels, percent agreement and Cohen's kappa (thresholds fixed in advance: 80% and 0.6) | in progress |
| Noise band from 5 repeated baseline runs | planned |
| Results store, comparison and reports | planned |
| CI gate and a deliberate regression it must catch | planned |
| Two-configuration comparison with holdout reported separately | planned |
| Docker image and deployment | planned |

Results (judge agreement, noise band, regression test, comparison) will be added here when they exist.

## Limitations so far

The full list will be in `docs/LIMITATIONS.md`. Known already:

- 53 of the 80 tuning cases come from LLM-generated questions that were used to tune the RAG app, so scores on them are optimistic. The holdout is the check.
- The holdout has 20 cases, so one case moves a rate by 5 points.
- The LLM judge is imperfect. Its agreement with human labels will be reported, including any failed first attempt.
- Free-tier rate limits make a full run take hours, and the target does not report token counts.
- Early scoring showed the rule-based fact matcher is too strict on paraphrased answers. Whether the matcher or the judge decides fact presence will be chosen from measured agreement with my labels.

## Reproduce what exists

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest tests -q
python tools/freeze_suite.py check
```

`tools/audit_suite.py` and the runner need the target repository next to this one (`~/fastapi-docs-rag`).

## Repository layout

- `suite/` frozen cases, hash, changelog
- `evalplatform/` schemas, suite loader, runner, rule scorer
- `targets/` adapter for the target endpoint
- `tools/` suite building, audit and freeze tools
- `tests/` unit tests
- `docs/` decision log and rubric
