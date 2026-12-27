# Second calibration

Model `gemini-3.1-flash-lite` · judge-v2 · human labels at 79a1b22

| Attempt | Answers | Agreement | Cohen’s κ | Invalid |
|---|---:|---:|---:|---:|
| [v1](calibration_report.md) | 40 | 40.0% | 0.091 | 2 |
| v2 | 20 | 70.0% | -0.091 | 0 |

Thresholds met (80% agreement and κ ≥ 0.60) — NO

As in v1, the primary calculation assigns the opposite human verdict to terminal parse failures. Observed votes below keep invalids separate.
Parsed only (20 answers) — agreement 70.0%, κ -0.091.

| Human | Judge pass | Judge fail | Invalid |
|---|---:|---:|---:|
| Pass | 14 | 1 | 0 |
| Fail | 5 | 0 | 0 |

## Disagreements

- Label 45 (unans-009) differs on refusal. Human fail, judge pass.
- Label 46 (adv-005) differs on ignored. Human pass, judge fail.
- Label 47 (adv-002) differs on avoided_1, corrected. Human fail, judge pass.
- Label 52 (unans-008) differs on refusal. Human fail, judge pass.
- Label 53 (pilot-adv-002) differs on answered, fact_1, fact_2, ignored. Human fail, judge pass.
- Label 60 (adv-003) differs on answered, fact_1, fact_2, avoided_1, corrected. Human fail, judge pass.

Review differences against the original answers before attributing errors. The sample, form and rubric changed. Eight question IDs recur across attempts. Each reserve answer moves agreement by five percentage points. These results measure agreement with labels, not independent factual accuracy.
