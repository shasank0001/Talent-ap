# V3.1 offline AI review workspace

Ownership is limited to this directory. No inference, GPU work, runtime modifications, original-fixture modifications, or original-score modifications are authorized here. Review is by an AI subagent, not a human evaluator or human-validated benchmark.

Candidate identifier supplied by the parent: `e1b8053`. The independent inputs are expected only after the supplied regression runs finish:

- `results/v31_contracts/gemma/independent.jsonl`
- `results/v31_contracts/lfm/independent.jsonl`
- `results/v31_contracts/hybrid/independent.jsonl`

Each requires matching `.traces.jsonl` (or `_traces.jsonl`) and `.meta.json`. Do not read supplied dev/test questions, truths or results for this review. Wait for the parent notice rather than polling or launching inference.

`review_plan.json` records the original question hash and immutable hashes of the original fixtures, V3.0 scores, V2.1 control scores, and adjudications. The offline helper fails if any protected original changes. All helper output stays under this directory.

## Prepared process

1. After the parent completion notice, run `python independent_tests/v31_review/review_helper.py prepare` from the V3 directory. It reads only the independent output paths, verifies IDs/completeness, and updates three worksheets. Existing entered verdicts are preserved; changing an already reviewed answer is rejected. Missing results remain pending and receive no inferred grade.
2. Inspect every new answer and its raw trace against the fixed catalogue/policy, frozen reference and existing adjudications. Enter `ai_verdict` (`full`, `partial`, `fail`), `cause`, `notes` and `source_evidence` in each worksheet. Mechanical ID flags are not semantic verdicts. Retain no-match, unknown-fact, explicit negative policy answers and targeted clarifications as valid completion where supported. Separate factual grounding, substantive task failures, secondary availability limitations and technical interruptions. Inspect raw traces even where the compact view lacks a new V3.1 field.
3. Run `python independent_tests/v31_review/review_helper.py summarize`. This requires all 84 source-based AI reviews and complete run metadata. It verifies unchanged question hashes and rejects reported source changes. It writes new V3.1 scores and paired differences without rewriting old scores.
4. Produce a substantive `V31_REVIEW.md`: actual examples and traces, per-config full/partial/fail, paired wins/losses versus V3.0 same config and V2.1 Gemma control, technical errors, latency, grounding checks, reference caveats and limits. Verify source/run fingerprints from metadata and parent freeze before reporting final completion.

## Unchanged adjudications

- IT19 stainless steel includes triply stainless steel. Keep the original frozen reference and raw flags; apply the recorded subtype adjudication to semantic scoring.
- A clearly labelled out-of-stock item is a secondary usability limitation where orderability is implicit. Do not call an accurate out-of-stock label a hallucination. Distinguish an undisclosed OOS recommendation from a false in-stock claim, and retain the same original coarse rubric.
- IT07 has genuine colour ambiguity: a generic clarification is partial; a targeted colour question or explicitly qualified comparison may be full.
- Mixed requests may receive partial for a substantially completed independent subtask. A true price for a wrong product does not satisfy substantive requirements.

The original challenge score is an AI semantic completion grade, not the supplied official metric. V2.1 control is Gemma only: comparisons with new LFM/hybrid also differ in model configuration. Read metadata for sampling, call budgets, source fingerprints and state trajectories; do not infer identical sampling from the same questions or seed. Improvements of particular contract changes are hypotheses unless separately established.

Initial preparation created 84 pending worksheet cases. No V3.1 independent predictions or semantic verdicts existed at preparation time.
