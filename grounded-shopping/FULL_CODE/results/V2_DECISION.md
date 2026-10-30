# V2 decision after reviewing V1 failures

This is a proposed implementation decision, not a claim of measured V2 improvement. V1 code, predictions and scores are unchanged. The 150-question reference is provisional; its diagnostic categories are investigation buckets, not independent ground truth about every root cause.

## Decision

Keep Gemma 4 E2B Q4 for the next version of the existing structured-search application. Prioritize category-aware extraction validation, explicit conversation-state operations, and supported policy intents. Keep exact catalogue filtering, deterministic ranking, factual templates and price verification. No evidence from this review justifies adding vector RAG, a vector database, multiple agents, or fine-tuning as the next step.

## Evidence

Gemma has 42 below-full-credit provisional-test cases: 31 action disagreements and 11 partial-credit cases. Its dominant action error is 29 unnecessary refusals. There are 24 entity/constraint diagnostic cases and 6 policy selection/routing cases. The 13 follow-up turns have only 8 correct actions; state errors overlap the other buckets and must not be added as an independent error count.

The current parser sees a flat list of 158 attribute names. `Constraint.field`, most values, and requested fields remain free-form strings. A valid JSON object can consequently contain `colour=linen`, `material=hard shell`, or `water_resistant=IPX7`. Search obeys those bad predicates correctly and returns zero records; the application then misreports an interpretation error as catalogue absence.

The catalogue directly confirms that linen belongs to `material`, IPX7 to `water_resistance_rating`, cherry to lip-balm `flavour`, and trolley size to `luggage_size`. Hard-shell is a phrase requiring `shell=hard`, not a literal material. Some mappings require semantic aliases rather than simply relocating an identical value.

`pending_ids` is stored in state and supplied to the model but is not used by code to restrict a clarification reply's candidate set. State merging also trusts the model's `follow_up` flag: the third kettle turn loses a capacity, while an iPhone-to-mobile-stand topic change carries old identity slots from the newly extracted plan.

The dishwasher error has an additional code cause: the global `dhul`/washing rule inserts apparel `care` into a cookware question. This is not exclusively an LLM failure. Category-aware field rules must replace that global mapping.

## Implementation order

### 1. Validate query meaning before treating it as a search

- Derive per-category field names, value types and observed vocabularies from the catalogue. Present the relevant subset to the parser, with a small candidate category set when category interpretation is uncertain.
- Represent missing knowledge and unknown requested fields explicitly. Restricting to known fields must not force an unsupported question such as country of origin into an unrelated supported field.
- Give each explicitly mentioned identity, filter and requested fact a validated source span. Verify the span, value normalization and appropriate category/field; an exact quoted span alone does not prove the interpretation.
- Distinguish `valid_plan`, `interpretation_uncertain`, `no_matching_product` and `missing_requested_fact` internally. Permit at most one repair call for a detected parsing inconsistency, using validation errors and candidate vocabulary. A second failure should ask for clarification when possible, rather than make a false absence claim.
- Never drop a valid user constraint merely because it produces no results. Explicit unsupported brands/values must remain constraints. Do not broaden blue to navy or cotton to cotton blend.

Primary code areas: `shopping/schema.py`, `shopping/catalogue.py`, `shopping/prompts.py`, `shopping/normalization.py`, and the pre-search branch in `shopping/engine.py`.

### 2. Make conversation changes explicit

- Replace the single follow-up boolean with validated operations such as `refine_search`, `resolve_variant`, `new_search`, `set_filter`, `remove_filter` and `request_field`.
- Code retains all existing constraints for a refinement unless a validated operation changes them. A category/topic change clears the relevant old state. In a new search, reject identity/filter slots supported only by an old message.
- Resolve a short variant reply against the pending candidate IDs and their verified attributes. After resolution, preserve the original requested fields.
- Test state transitions end to end, including a refusal followed by a new product, a retained capacity followed by a superlative, and explicit removal/replacement of constraints.

Primary code areas: `shopping/schema.py:Conversation` and `shopping/engine.py`.

### 3. Compile the small policy into supported intents and rules

- Create reviewed records for supported policy topics with subsection IDs, conditions, exceptions and canonical text. Preserve the source document and exact citations.
- Let language interpretation choose a supported intent or `unknown`; require support for the actual topic, not just a related subsection. Payment methods do not establish EMI availability.
- Use deterministic handling for well-defined shipping thresholds, cancellation stages, opened-item exceptions and missing-warranty semantics. Keep full-policy context as a fallback for ambiguous policy interpretation, with support checks.
- Route product comparisons separately from store price-matching requests. Preserve partial supported information for genuine mixed requests without inventing support for the other part.

Primary code areas: `shopping/prompts.py`, `shopping/engine.py`, and a new reviewed policy-rule module.

### 4. Improve identity and output completeness

- Resolve brand, product line and category jointly using catalogue-derived candidates. Require agreement across signals before correcting a misspelling. Do not simply lower every fuzzy threshold.
- Improve multiword/short line detection and field aliases for count, size, ingredient, toy animal/theme and dimensions. Include code rules in the same category-specific validation contract as model output.
- Preserve complete filters before selecting displayed examples or computing rankings. Cite only records that match those constraints.
- State the requested facts; when explaining a discount, include selling price, MRP and computed discount. Do not make unrelated absent fields a reason to refuse an otherwise answerable request.

## Verification plan

Keep the existing V1 results as the comparison. Add one improvement group at a time and rerun the 40 official dev questions and all 150 provisional comparisons, reporting exact action matches separately from partial-credit score. Inspect newly introduced errors and valid-constraint violations, not only total score. Track unnecessary refusals, follow-up correctness, required-fact coverage, unsupported prices, and live p95 latency/token usage.

Because the 150 references have now informed development, future scores on them are regression results, not an untouched evaluation. Add a fresh catalogue-derived challenge set, separated by product line and phrasing, including genuine no-match requests and policy gaps. Review a sample independently. Do not change provisional labels just to remove disagreements.

Acceptance criteria: no unsupported prices or relaxed explicit constraints; all known state-loss/topic-change regressions fixed; improvement on the fresh challenge set as well as the regression sets; and measured latency for any additional repair calls. No numerical score gain is promised until this version is implemented and measured.
