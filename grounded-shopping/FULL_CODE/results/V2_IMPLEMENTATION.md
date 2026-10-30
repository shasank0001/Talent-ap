# Implemented V2 changes

The V1 source snapshot and original benchmark folders are retained. The current application uses V2.1 with Gemma. Full measurements and paired regressions are in `V2_COMPARISON.md`. LFM was measured on V2.0 and is retained as an unsuccessful experimental backend.

## Context and prompt contract

- `shopping/context.py` builds category-specific field definitions, canonical values, value types and aliases from the actual catalogue. It supplies relevant brand/line candidates and a dynamic JSON schema, not the old flat list of 158 attribute names. The parser does not receive product prices or stock values.
- `shopping/prompts.py` asks for current-turn edits with explicit operations. It separates requested facts from filters and explains unknown fields/values, topic changes and genuine variant choices.
- The explicit `unknown` field path preserves unsupported information requests. Explicit unknown brands or values are not silently widened into available alternatives.

## Semantic validation

- `shopping/interpretation.py` verifies evidence phrases and the meaning of numeric conversions, categorical values and boolean filters. A value assigned to an incorrect field can be relocated only when the category supplies an unambiguous supported field.
- Product descriptions such as “king size” or “65W charger” do not become invented brand/line constraints. Explicitly identifying a descriptor-like term as a brand remains an ambiguity that must be resolved.
- A model-selected category alone cannot establish that an unsupported requested product type exists. Brand/line spelling resolution retains raw shopper spelling and applies conservative transliteration equivalences while preserving candidate collisions.
- Invalid interpretations permit one semantic repair. An unresolved interpretation asks for clarification; it does not claim the catalogue has no matching item.
- Explicit unitless budget phrases determine the price field and complete number. They cannot overwrite an earlier thickness/capacity just because the model used the wrong slot.

## State handling

- `new_search`, `refine_search` and `resolve_variant` replace reliance on a single model boolean. Stored constraints remain authoritative until explicitly changed or removed.
- Old constraints repeated by the model are not revalidated against a later question that did not mention them. New edits must have current-turn evidence.
- Replacing a field already replaces its old value; a redundant removal does not require an additional “remove” phrase. Genuine removals still require an explicit instruction.
- Code resolves variant replies inside the pending candidate set. Pure ranking requests over the active search execute directly from validated state without allowing the model to invent new slots.
- Field-only modifiers such as “Only lavender” retain the active material/category even if the model chooses new_search. Country-of-manufacture questions remain unknown information requests rather than inheriting fact requests from product-title adjectives. Scalar membership constraints are normalized to their typed field operators.
- Policy-only turns retain the active product plan. Explicit policy phrases, including money-back follow-ups, go directly to full-policy selection rather than product-field extraction.

## Verification and evaluation

Exact catalogue filtering, numerical ranking, cited factual templates and price verification remain deterministic. Runtime inference reads no answer keys. Source hashes are captured before inference, and benchmark reporting is rejected if runtime files change during a run. Previous run directories cannot be overwritten accidentally.

There are 49 passing unit tests, including source-evidence validation, unknown-value preservation, state retention and removal, pending-candidate scope, supported-type checks, policy routing and price integrity. The test set was extended using synthetic records; no model server is needed for unit tests.

Both requested local models were measured on V2.0 using 40 official dev questions and the 150 provisional references. After additional general state and field fixes, the selected Gemma backend was rerun on V2.1; LFM was not rerun on that revision. A separate 40-question synthetic challenge compares actual V1 and V2 Gemma inference on source-derived lookups, impossible budgets, missing information, unknown brands and four three-turn searches. V1 scored 35/40 exact actions; initial V2.0 scored 34/40, exposing regressions; final V2.1 scored 40/40. Those cases informed the final fixes. It is a regression challenge rather than an official or human-labelled generalization benchmark.

Prompt and rule development has used the supplied dev set and reviewed V1 failures. Improvements on those sets must therefore be reported as development/regression results. Additional repair calls and richer output can increase latency; the comparison report includes actual per-query token usage and timing. Remaining policy selection, identity and interpretation failures are retained in the failure report rather than hidden or fixed by changing reference labels.
