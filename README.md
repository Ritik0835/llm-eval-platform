# LLM Evaluation and Regression-Testing Platform

A test harness that answers one question: **after I change a prompt, a model or a retrieval setting, did my LLM application get better or worse, and is the change bigger than normal run-to-run noise?**

> **Work in progress.** The offline CI gate caught a deliberate citation regression and passed after the revert. Live baseline collection and a comparison of two RAG configurations are pending.

## The problem

LLM applications change often and fail quietly. Spot-checking a few questions cannot tell a real regression from ordinary variation, and an LLM judge that nobody measured is just another opinion. This project builds the measurement: a fixed, versioned test suite, repeated runs, scorers whose accuracy is measured against human labels, and a rule that a drop only counts as a regression if it is larger than the measured noise.

## Design

```
versioned test suite (frozen, SHA-256 hashed)
  -> runner: calls the target endpoint, N repeats per case, saves every raw output
  -> deterministic rule scores -> SQLite -> category comparisons after baseline acceptance
  -> separate advisory judge calibration against human labels
  -> separate offline CI replay of 20 recorded answers -> Markdown evidence
```

Not in scope for version 1: a web dashboard, multiple apps, automatic prompt tuning. Those were rejected on purpose and the reasons are in `docs/decisions.md`.

## What exists today

- **Test suite v1.0, frozen.** 100 cases in five categories: answerable (50), unanswerable (15), multi-fact (15), citation-required (10), adversarial (10, false premises and hidden instructions). 80 cases are for tuning and 20 are a holdout that is reported separately. The hash is in `suite/v1/SUITE_HASH.txt`, and any edit means version 1.1.
- **Every case was checked by hand** against the documentation text, and every gold section is audited by `tools/audit_suite.py`.
- **A runner** that calls the target's `POST /ask`, repeats each case, paces calls under rate limits, records every attempt including failures, resumes after an interruption, and refuses to continue if the suite hash or the target's code changed unless a documented amendment exists.
- **A rule scorer** with unit tests: format, normalized refusal text, citation validity, gold-section citation, required facts by token overlap, and a check for obeyed prompt injections.
- **A decision log** (`docs/decisions.md`) where thresholds and methods were written before any scores existed.

## First target and judge

The first target is my own RAG application over the FastAPI documentation (hybrid retrieval, a reranker, and a Groq `openai/gpt-oss-120b` generator). The advisory judge is Gemini 3.1 Flash Lite.

## CI evidence

[PR #10](https://github.com/Ritik0835/llm-eval-platform/pull/10) removed citation metadata from four recorded answers and then restored it.

| Run | Citation cases passing | Gate | Evidence |
|---|---:|---|---|
| [Original](https://github.com/Ritik0835/llm-eval-platform/actions/runs/52211523083) | 3/4 | Pass | Fixed reference |
| [Removal](https://github.com/Ritik0835/llm-eval-platform/actions/runs/52212238545) | 0/4 | Fail | [Failure log](reports/ci_failure.md) |
| [Revert](https://github.com/Ritik0835/llm-eval-platform/actions/runs/52212626084) | 3/4 | Pass | [Recovery log](reports/ci_recovery.md) |

The [offline gate](docs/E8.md) replays four tuning cases per category. A pass means no previously true check was lost. Three of the 20 answers already fail the overall rule score. All four citation cases lost individual checks during removal. Changes to a live model or prompt require new recordings.

## Calibration and live evaluation

| Attempt | Answers | Agreement | Cohen’s κ | Invalid outputs |
|---|---:|---:|---:|---:|
| [First](calibration/calibration_report.md) | 40 | 40% | 0.091 | 2 |
| [Second](calibration/calibration_report_v2.md) | 20 | 70% | −0.091 | 0 |

Neither attempt met both thresholds of 80% agreement and κ ≥ 0.60. The judge stays advisory. [SQLite storage and comparison](docs/E7.md) support incremental imports and deterministic scoring. A five-repeat baseline is required before accepting noise bands. See [limitations](docs/LIMITATIONS.md).

## Docker smoke test

Build from the repository root. The build downloads dependencies. The default command replays the fixed recordings without network access.

```sh
docker build -t llm-eval:local .
docker run --rm --network none llm-eval:local
docker run --rm --network none llm-eval:local python tools/smoke_drill.py
```

See [container usage](docs/container.md) for runner instructions.

## Local tests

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
