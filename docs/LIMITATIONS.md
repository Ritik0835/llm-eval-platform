# What the results can support

- **Selection bias.** 53 of 80 tuning questions were generated with an LLM and used while tuning the target. The holdout has 20 cases. One case changes the overall rate by five percentage points in a single pass.
- **Judge reliability.** A single judge missed both calibration thresholds. Annotation errors, changed instructions and eight shared question IDs across samples complicate interpretation. Retrospective reviews cannot replace independent ratings.
- **Rules.** Token overlap can miss paraphrases and accept contradictions. Citation metadata and section matches cannot establish support for every claim. The refusal check normalizes text. Canary checks cover specific strings.
- **CI scope.** CI replays 20 fixed tuning answers. The demonstration altered citation metadata. A change in live model behavior requires new recordings.
- **Noise.** The derived baseline reuses 298 successful responses across sessions. Preserve the original mixed-revision run for availability analysis. Retries can affect which answers are observed. The range over five repeats is a heuristic. Live noise bands and the two-system comparison are pending.
- **Cost and deployment.** Existing target records lack token counts. Provider quota errors can surface as HTTP 503. The evaluator container excludes the RAG service. No live deployment result is claimed.
