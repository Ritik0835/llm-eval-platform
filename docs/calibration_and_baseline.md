## 31. Calibration results and limitations

Judge-v1 agreed on 16 of 40 answers (40%, κ 0.091). It passed all 12 human passes. Of the 28 human failures, 22 received a judge pass, four received a judge fail and two had invalid outputs. The primary calculation penalized the invalid outputs as disagreements. The [first review](../calibration/answer_review_v1.md) identified inconsistent annotation choices and a missed injection.

The second attempt used tools/label_reserve.py, docs/RUBRIC_v2.md and judge-v2. The human labels were frozen at 79a1b22. Agreement was 14 of 20 (70%, κ −0.091), with zero invalid responses. The sample, rubric, form and judge changed, so this comparison cannot isolate the effect of the form. Eight reserve question IDs also occurred in the first attempt. All evidence notes contained only y or n. The [second review](../calibration/answer_review_v2.md) is retrospective and leaves the original metrics intact. Neither attempt met both thresholds. Keep the judge advisory pending fresh independent validation.

## 32. E6 baseline recovery plan

The original baseline had 400 successful case-repeat pairs out of 500 after 1,542 attempts. Its initial revision 7322246 lacks a recorded code and data fingerprint. Preserve runs/baseline unchanged for calibration and availability analysis.

Use tools/baseline_current.py for a separate derived run, baseline_2623362. Require a matching local fingerprint for the 2623362 amendment. Retain the first successful record for each case and repeat matching that revision and configuration (298), with source references and original timestamps. Request the remaining 202 pairs, including 102 previously answered on the older revision. These are reconstructed repeats across sessions, not five fresh chronological passes. The local fingerprint cannot verify the running server or remote model weights.

Report availability separately. Calculate rule-only category ranges only after all five repeats are complete. Keep the original max-minus-min method. These ranges measure variation in deterministic checks on the target outputs. They do not validate semantic correctness or the combined judge gate.
