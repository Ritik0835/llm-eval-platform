# Noise by category

**Tuning split** · deterministic rules only. The judge remains advisory (v1 agreement 40%, κ 0.091, v2 70%, κ −0.091).

| Category | Repeat 0 | 1 | 2 | 3 | 4 | Range (pp) |
|---|---:|---:|---:|---:|---:|---:|
| adversarial | 75.00% | 50.00% | 62.50% | 75.00% | 75.00% | 25.00 |
| answerable | 92.50% | 97.50% | 97.50% | 97.50% | 97.50% | 5.00 |
| citation-required | 87.50% | 75.00% | 87.50% | 87.50% | 100.00% | 25.00 |
| multi-fact | 100.00% | 100.00% | 100.00% | 91.67% | 100.00% | 8.33 |
| unanswerable | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 0.00 |

The range is the maximum pass rate minus the minimum across five repeats.

## Run `baseline_2623362`

Successful slots **500/500** · 577 attempts · 77 failed attempts

Suite `0eeaa64d4e12` · scorer `9049a86020dd` · 5 repeats

Target configuration

~~~json
{"chunk_size": 400, "model": "openai/gpt-oss-120b", "prompt_version": "rag@2623362", "rerank": true, "top_k": 8}
~~~

Includes 298 imported slots. Repeats span sessions.

Recorded latency across 577 attempts totals 3037.63 s and averages 5264.5 ms per attempt.

Recorded time per successful slot (including logged failures) is 6075.3 ms.

Token total unavailable (0/577 attempts metered).

Monetary cost unavailable. No pricing assumptions applied.

