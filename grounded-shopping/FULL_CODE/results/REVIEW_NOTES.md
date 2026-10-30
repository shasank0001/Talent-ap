# Interpretation of the frozen experiment

This file distinguishes observed application failures from scorer/reference limitations. The machine-readable scores and all per-question details are in `FAILURE_ANALYSIS.md` and each model's results directory. The application was not changed in response to the provisional-test comparison.

## What the Gemma run shows

Official dev: 39/40 exact actions, score 0.975. Provisional test: 119/150 exact actions, score 0.769750. Zero unsupported prices were detected in either split. The shipped baseline scored 0.731500 on dev and 0.638067 against the same provisional test reference.

The 150-question comparison has 42 below-full-credit cases: 31 action disagreements and 11 partial-credit cases. Diagnostic buckets are 24 entity/constraint extraction or resolution, 6 policy selection/routing, 4 candidate-set/ambiguity, 4 requested-field completeness, 3 intent/candidate-set, and 1 requested-field/unknown handling. These buckets indicate the likely investigation stage, not independently proven root causes in every case.

The primary failure is over-refusal: 29 questions considered answerable/ambiguous by the reference were refused. Refusal precision was 0.5606 despite recall 0.9737. A conservative action is not automatically a correct action.

## Cases checked against the source records

- `Q-0PTSKHTK`, official dev: “krida ion flex football rate?” becomes an invalid colour filter `flex`, yielding refusal instead of the expected two-variant clarification. This is an extraction failure despite the right brand and line being identified.
- `Q-DIP6XIEG`: the 1.5-litre requirement is lost on the third turn of a glass-kettle search. The assistant quotes a real 1.2 L product at 389; the constrained reference winner is a 1.5 L product at 589. Price copying works, but it answers the wrong candidate set.
- `Q-7REIEJUB`: after an iPhone refusal, the mobile-stand request still carries `brand=iphone` and `product_line=15` from model output, despite `follow_up=false`. Application-owned state alone is insufficient when a model copies old slots into a supposedly fresh plan.
- `Q-HTQYHGG9` and its follow-ups: `linen` is incorrectly added as a colour as well as a material. The false constraint contaminates subsequent turns and causes avoidable refusals.
- `Q-D4ASFWGU`: EMI is a policy gap, but the model selects a related payment subsection and returns action `answer`. The returned text is an authentic policy quote; its existence does not establish an answer to the EMI question.
- `Q-LXMCLJUW`: a dishwasher question requests both `dishwasher_safe` and the unrelated apparel field `care`. Missing `care` then causes refusal even though dishwasher safety is available.
- `Q-QESX84E6`: `neem` is omitted as an ingredient constraint. The assistant asks for clarification but cites irrelevant face washes, so the action alone is insufficient.
- `Q-36SGG0EQ`, `Q-Z739P7NK` and `Q-B2IWLQZQ`: the requested cabin size or cookware diameter is omitted. Shared warranty/induction facts are true across the returned variants, but extra irrelevant citations correctly reduce precision credit.

## A partial-credit result that is not an invented fact

For `Q-G3SQO6UW` (“kitna discount”), the assistant states `discount_inr=600` for `SKU-4W2Z2JDU`, correctly computed from the catalogue. The provisional reference additionally requires selling price 399. The evaluator grants only 0.9 because the price is not explicitly stated. This is a completeness/reference-contract difference, not a false discount. No reference labels were edited to improve the score.

## Next engineering priorities

1. Give the parser category-specific field names, value types and controlled vocabularies. Prevent `colour=linen`, `material=hard shell`, generic `size` for luggage, and `water_resistant=IPX7` before search.
2. Validate every extracted slot against its supporting current-turn phrase. On a new topic, reject inherited names/filters that are not present in the current request. Add explicit retain/replace/remove operations for state rather than relying only on a model boolean.
3. Treat policy topic support separately from selecting a related section. Add checks for absent topics and policy exceptions. Quoting the full correct source does not guarantee relevance.
4. Improve catalogue-derived identity resolution for split/misspelt names while preserving unknown-brand refusal. Do not lower fuzzy thresholds globally merely to improve recall.
5. Separate requested output fields from product-matching constraints, including laptop fit and size availability. Preserve all explicit dimensions for candidate membership even when requested facts happen to be shared across variants.

These are interpretation/validation issues. The experiment does not establish a need for vector retrieval or a vector database. It also does not prove embeddings would never help unfamiliar paraphrases; no embedding ablation was run.

## LFM3 Q8 comparison

LFM3-1.7B Q8_0 scored 0.717500 on official dev (30/40 exact actions) and 0.543058 against the provisional test reference (85/150 exact actions). The scorer's action component is 0.5733 on test because it additionally awards partial credit to two answers that should have been clarifications; this must not be reported as 86 fully correct actions.

There are 77 below-full-credit test responses, including 65 action disagreements. Of those 77 diagnostic cases, 56 involve entity/constraint extraction or resolution, 7 policy selection/routing, 7 intent/candidate set, 4 candidate-set/ambiguity, 2 requested-field/unknown handling, and 1 field completeness. The model refused 58 questions that the reference considered answerable or ambiguous. Follow-up action agreement was 5/13, versus Gemma's 8/13. Neither final model run had transport, schema-validation or model-outage fallbacks, and both had zero unsupported prices.

Examples in the official dev output include inventing `brand="king size"` for a bedsheet request, adding `material="cotton"` to a mat query that never mentioned cotton, and substituting `Flexmora` for the misspelt `krida` brand. Some extraction evidence strings contain the model's own deliberation rather than a shopper phrase. The JSON is syntactically valid; its semantics are not reliably valid.

LFM's policy selector repeatedly chose sections 6.1–6.3 for unrelated warranty/loyalty questions. A separate three-question probe with prompt caching explicitly disabled still failed the warranty and unsupported-loyalty questions. This does not rule out every runtime/template interaction, but shows those two failures are not fixed merely by turning prompt caching off. Probe outputs are in `lfm_no_cache_policy_probe.json` and are not mixed into the benchmark scores or latency.

Gemma's average test latency was 1,597 ms (p95 2,006 ms); LFM's was 1,223 ms (p95 1,740 ms). The common greedy/schema-constrained prompt was iterated on Gemma dev before being frozen, and no LFM-specific prompt tuning was done. Therefore these numbers support choosing Gemma for this implementation, not a universal model ranking. LiquidAI recommends different general sampling settings and notes that disabling thinking can be inconsistent; see the model card linked in the README.

The canonical `submission/R3_predictions.jsonl` uses Gemma, chosen by its higher official dev score. Separate Gemma and LFM prediction files are retained. All 150-question scores remain comparisons with the user's provisional reference, not official test results.
