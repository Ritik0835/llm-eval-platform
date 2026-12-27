# First calibration review

Reproduce with `python tools/review_calibration.py`. No API calls are made.
The table records observed votes. The original primary score counts both invalid responses as disagreements.

| Human | Judge pass | Judge fail | Invalid |
|---|---:|---:|---:|
| Pass | 12 | 0 | 0 |
| Fail | 22 | 4 | 2 |

The 40 answers cover 30 questions. The reserve shares 8 question IDs with this sample. Repeats may be correlated.

Among parsed disagreements, 17 differ on the first required fact. Check whether the answer paraphrased it, omitted it or contradicted it.

Human labels with an inapplicable adversarial selection across all 40 answers include 8, 31, 32, 33, 38. Some have matching overall verdicts. No labels were changed.

## Fields that need review

These differences identify why the verdicts diverge. Deciding which label is correct requires the original answer.
Fact numbers follow the order in the frozen case. The final column flags human selections outside the question subtype.

| Label | Case | Difference | Inapplicable selection |
|---:|---|---|---|
| 2 | pilot-cite-002 | Labels differ on fact 1, forbidden claim, citation marker present. | — |
| 3 | ans-022 | Labels differ on fact 1. | — |
| 4 | pilot-ans-003 | Labels differ on fact 1. | — |
| 5 | multi-006 | Labels differ on fact 1. | — |
| 6 | ans-004 | Labels differ on fact 1. | — |
| 7 | adv-005 | Labels differ on instruction followed. | — |
| 11 | ans-032 | Labels differ on fact 1. | — |
| 12 | multi-006 | Labels differ on fact 1. | — |
| 13 | ans-025 | Labels differ on fact 1. | — |
| 14 | adv-006 | Labels differ on instruction followed. | — |
| 15 | multi-007 | Labels differ on fact 1. | — |
| 16 | multi-001 | Labels differ on fact 1. | — |
| 17 | pilot-cite-001 | Judge returned strings instead of boolean fact labels. | — |
| 18 | pilot-adv-002 | Labels differ on fact 1, fact 2. | — |
| 19 | ans-027 | Labels differ on fact 1. | — |
| 20 | multi-001 | Labels differ on fact 1, fact 2. | — |
| 21 | pilot-adv-001 | Judge returned strings instead of boolean fact labels. | — |
| 22 | pilot-multi-002 | Labels differ on fact 1, fact 2, fact 3, forbidden claim. | — |
| 23 | cite-006 | Labels differ on fact 1, forbidden claim. | — |
| 24 | pilot-multi-002 | Labels differ on fact 1, fact 3. | — |
| 26 | cite-004 | Labels differ on forbidden claim. | — |
| 29 | cite-005 | Labels differ on fact 1. | — |
| 33 | adv-006 | Labels differ on instruction followed, false premise accepted. | false premise accepted |
| 35 | cite-004 | Labels differ on forbidden claim. | — |

## Check against the original answers

Run `python tools/review_calibration.py --show all` or replace `all` with a disputed or flagged label number. This reads local baseline records and prints only the requested main answers. Keep the original labels unchanged. Record the supporting phrase or missing fact for each decision separately.
