# V3.1 implementation and evaluation

Status: **evaluation stopped at the user’s request to finish faster**. Implementation and 38 tests are complete. Completed live evaluation: **230 turns** (Gemma 40 dev +150 provisional; LFM 40 dev). Incomplete attempts are preserved and excluded from scores. The candidate runtime is commit `e1b8053` on `v3.1-contract-fixes`; V2.1 remains selected. Runtime/prompts have not changed during evaluation.

## Completed Gemma regression comparison

| Measurement | Frozen V3.0 Gemma | V3.1 Gemma |
|---|---:|---:|
| Official dev primary score (40) | 0.182500 | 0.421000 |
| Our provisional-reference primary score (150) | 0.232400 | 0.426267 |
| Full-credit test responses | 21/150 | 51/150 |
| Exact test actions | 48/150 | 67/150 |
| Test turns with budget-exhaustion event | 111/150 | 25/150 |
| Test mean / p95 latency | 5.17 / 8.27 s | 5.72 / 8.58 s |

The 150 references are ours, not official hidden truth. Dev and provisional questions informed earlier development, so these are regression measurements. Primary score and exact action agreement are not percentages of fully correct answers. Gemma improves over this V3.0 implementation, while remaining far below V2.1's supplied regression scores (1.0000 dev, 0.911017 provisional test). Novel-conversation and hybrid comparisons were not completed; no promotion is justified from this table alone.

V3.1 Gemma had two handled per-turn errors on dev and eleven on test. Test model-call attempts included 25 schema validation errors and one read timeout; the timeout recovered on retry. Mean latency includes that recovered slow turn (maximum 178.22 s). A separate desktop interruption later stopped the driver and Gemma server: completed Gemma batches were retained; the incomplete 39-turn LFM dev attempt was preserved under `interrupted_attempts/` and rerun. The same cached Gemma/server settings were restored for remaining batches. Interrupted attempts are not combined with completed-batch scores.

## LFM and remaining scope

LFM Q8 dev score fell from V3.0's **0.296500 to 0.080000**: 8/40 exact actions, zero full-credit answers, 36 clarifications, three refusals and one answer. It averaged 17.10 s per dev turn and had 11 handled per-turn errors plus 25 budget-exhausted turns. This explains much of the evaluation delay. The new strict task/state contracts are not working reliably with this configured small model.

LFM test stopped after 12/150 turns and has no reported full-test score. The hybrid, alternate reviewer, existing challenge, new challenge and paired tagged-V3.0 runs were not completed. Preflight hybrid probes used earlier evolving code and are not final-candidate accuracy evidence. Independent reviewers prepared rubrics/helpers but did not grade a completed V3.1 challenge.

The post-run source audit verified **218 stated prices and 329 structured facts with zero mismatches** across the 230 completed turns. Policy citations/quoted source text and frozen runtime/evaluation hashes passed their checks. These checks do not prove relevance or semantic coverage. Observed GPU peak across recorded samples: **3792 MiB**. Evaluation/GPU-monitor processes are stopped; local model servers remain available.

## Concrete remaining failures observed so far

- **Malformed normalized constraints.** Thirteen Gemma test turns encountered a typed task constraint with `value=None`. For example, “cheapest” was misclassified as a price bound without a numerical value rather than a ranking task. Execution rejected impossible constraints, then repeated calls exhausted the budget. Missing typed values must be validated before the actor is asked to satisfy them; canonical/logically equivalent filter representations also need better treatment.
- **Identity/category mistakes can still become false absence.** A named earphone was searched in Wireless Earbuds; the actual identity belongs elsewhere. The reviewer accepted the resulting no-match. An identity found in another category should trigger scope repair, and unresolved identity should not automatically prove absence.
- **Policy selection/review still misses the asked rule.** A credit-card EMI question received the general accepted-payment-method section. Source quoting was correct but did not answer EMI availability. The reviewer currently gets selected sections and full policy only for claimed gaps; complete policy context is also needed to check competing rules/exceptions for positive answers.
- **Malformed native tool arguments persist.** Some model calls omit required filter fields, operators or values. Types/reference validation catches them, but repeated failures still cause generic clarification. This is separate from factual-value verification.

Example traces: `gemma/dev.traces.jsonl` (`Q-XQWWSYGH`, `Q-CMQ3FPMX`) and `gemma/test.traces.jsonl` (`Q-PMOBW5ZL`, `Q-D4ASFWGU`), under `grounded-shopping-v3/results/v31_contracts/`. These cases were inspected after freeze; no code changes were made to improve their scores.

A prior V3.0 no-match failure, `Q-Y9NLBBEV`, now returns a supported refusal with full dev credit. This demonstrates the intended termination improvement for that regression example; it is not broad accuracy evidence.

## Evaluation scope and provenance

The complete planned comparison is 790 V3.1 turns plus 72 paired V3.0 baseline turns: three primary assignments on 40 dev +150 provisional +28 existing-challenge +24 new-challenge messages; alternate Gemma reviewer on dev/new challenge; all three old assignments on the new challenge. New challenge authorship and review are AI-based, not human evaluation. Its questions were independently authored and withheld during implementation, but accidentally displayed by a Git whitespace check after implementation/tests were complete and before the formal run freeze. No runtime edits followed. Expected answers remained unread by the implementer before inference.

The existing challenge is regression data now. The new 24-message challenge is small and deliberately compositional; its grading is not a population estimate. Final independent reviews will preserve original rubrics and disclose uncertainty. Facts/citations and task relevance are assessed separately.

## Artifacts

- [Implementation](V3_1_IMPLEMENTATION.md).
- [Runtime/evaluation freeze](../grounded-shopping-v3/results/v31_contracts/freeze.json).
- [Resume/provenance record](../grounded-shopping-v3/results/v31_contracts/resume.json).
- Predictions, exact requests/responses and full traces: `grounded-shopping-v3/results/v31_contracts/{config}/`.
- Frozen V3.0 reports: [V3 results summary](V3_RESULTS.md).

38 synthetic tests pass; lint/format checks pass. The completed-batch source audit and frozen-file checks are in `SOURCE_AUDIT.partial.json`; `STOPPED.json` records exact completed and cancelled scope. Correct source facts do not prove correct interpretation or complete answers.

## Decision

Keep **V2.1 Gemma** selected. V3.1 Gemma improves on frozen V3.0 regression outcomes, but still fails many tasks and the configured LFM path regresses. Do not promote the hybrid without its own completed evaluation. Prioritize validation of incomplete typed constraints, catalogue-wide identity resolution and full-policy review context before another broad model matrix. The current checkpoint remains reversible and all partial artifacts are labelled.
