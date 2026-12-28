# Offline smoke replay

**PASS**

20 recorded tuning answers, 0 cases lost checks.
The gate checks for lost rule checks against fixed recordings. It does not estimate live quality or use E6 noise bands.

| Category | Reference passes | Replay passes | Lost checks by case |
|---|---:|---:|---|
| adversarial | 2/4 | 2/4 | — |
| answerable | 4/4 | 4/4 | — |
| citation-required | 3/4 | 3/4 | — |
| multi-fact | 4/4 | 4/4 | — |
| unanswerable | 4/4 | 4/4 | — |

Reference cases already failing the overall rule score are adv-002, adv-004, cite-001.

Extracted from the [GitHub Actions job log](https://github.com/Ritik0835/llm-eval-platform/actions/runs/52212626084/job/161459826319) for commit `7a316b4` on [PR #10](https://github.com/Ritik0835/llm-eval-platform/pull/10). Timestamps removed.
