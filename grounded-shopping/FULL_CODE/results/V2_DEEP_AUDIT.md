# V2.1 deeper failure audit

This reviews the saved selected Gemma V2.1 run. All 25 responses below full credit were inspected against their extractions, state, source code and relevant catalogue/policy data. A simple explicit-categorical-value screen across all 150 traces found no additional mismatches among full-credit responses; that limited screen does not establish that all 125 are semantically correct. An offline engine probe reproduced an additional consequence of the observed comparison-contract defect. No runtime code, reference labels or selected predictions changed; no new inference benchmark was run.

The 150 references are provisional. The measured score remains 0.911017: 125 full-credit responses, 16 partial and nine zero-credit. There are nine action disagreements. Zero unsupported prices and zero runtime errors do not establish correct interpretation.

## Root-cause grouping

These are manual primary-cause assignments, one per below-full-credit response; several have secondary defects. Lost score is the sum of (1 - per-question score), not a predicted improvement from fixing that group.

| Primary cause | Responses | Lost score points |
|---|---:|---:|
| Dropped explicit product requirements | 12 | 2.8975 |
| Wrong policy support selection | 4 | 3.6000 |
| Reversed numeric comparison | 1 | 0.6000 |
| Follow-up intent and propagated previous error | 1 | 1.0000 |
| Wrong requested attribute | 1 | 0.1500 |
| Spurious removal exhausts repair | 1 | 1.0000 |
| Incorrectly normalized evidence exhausts repair | 1 | 1.0000 |
| Product description accepted as brand | 1 | 1.0000 |
| Incomplete comparison targets and omitted colours | 1 | 1.0000 |
| Existence request treated as attribute lookup | 1 | 1.0000 |
| Reference asks for extra price alongside correct discount | 1 | 0.1000 |

## Confirmed deeper problems

### 1. Validating returned slots does not validate coverage

In 12 cases the parser leaves out a real product requirement, such as SPF 50, Kashmir/English willow, wireless, hard shell, cabin size, four jars, a laptop compartment, diameter or teddy bear. Many have `constraints: []` directly in the raw model output. These omissions survive because semantic validation examines only returned constraints. The legacy phrase guards recover selected colours/materials/units/budgets but do not cover these fields generally. The observed failures are not a top-k retrieval problem.

Verified examples: filtering the complete source catalogue by SPF=50 and available stock gives a cheapest price of Rs249 (SKU-PEJNIOVV), while the recorded answer selects an SPF 30 item at Rs219. Hard-shell cabin bags have a minimum of Rs1759 (SKU-W7V6UM60), while the recorded answer selects a soft-shell item at Rs1039. For English willow, the source minimum is Rs2989; the recorded answer searches all bats instead.

Relevant implementation: `shopping/interpretation.py:163` validates the returned slots; `shopping/normalization.py:219` begins the hand-built augmentation rules. Next requirement: check question-to-plan coverage for unambiguous known field values and explicit quantities, preserving unknowns and distinguishing requested facts from requirements.

### 2. Comparisons can omit an entire requested product

In Q-RQGDGOTG the parser puts Padvi/AstraOne in top-level brand/line and Stepzo/DuneMini as the only item in `targets`. Both blue constraints are missing. `shopping/engine.py:145` loops only over `plan.targets`; top-level identity is used as a fallback for missing target identity, not appended as an extra comparison item. Neither the schema nor engine requires two resolved comparison targets.

The recorded response clarifies among Stepzo colours. To isolate the second defect, an offline probe restored blue to both scopes but retained that recorded target structure. The engine then answered with only Stepzo blue at Rs2639 and called it the lowest price. `verify()` accepted the answer; Padvi blue at Rs899 was entirely absent. This proves that fixing colour extraction alone would not fix this comparison. Require a single canonical list containing every comparison item, at least two distinct resolved products, and coverage of identities mentioned in the question.

### 3. Numeric validation checks the number, not its meaning

Q-FMP5SPB4 correctly extracts the number 17 but uses `fits_laptop_upto_in < 17`. The requirement that a 17-inch laptop must fit requires capacity >=17. `shopping/interpretation.py:344` validates numeric type and source number; it does not validate operator direction. Category context currently supplies field names/types/values, with no explicit definition of the capacity relation. Q-PIXS6SVK also answers only laptop_compartment=yes to a 15.6-inch fit question. A compartment alone does not prove fit. Add field semantics and requested-value comparisons; do not turn a fit question about a named item into a filter that hides a negative answer.

### 4. Policy false refusals bypass semantic repair

Of the 16 policy-routed questions, four responses select incorrect support. Price matching (7.4), out-of-stock preorders (2.5) and international/Dubai delivery (2.3) are explicitly covered, but the model returns unsupported=true. Sale returns should use 7.5; the model selects 1.1/1.2/1.5. The complete policy is passed to the selector; there is no missing retrieved chunk. `shopping/engine.py:126` immediately trusts unsupported=true or an empty list, without a semantic coverage check or repair comparable to the product parser. A compact policy-topic index and support/exception validation are the next candidates.

### 5. Evidence checks have both false acceptance and false rejection

Q-QESX84E6 accepts “neem face wash kit” as a brand from “neem face wash kitne ka hai”. Compact substring evidence admits the partial Hindi word; the description guard does not remove the residual “kit”. The search then falsely refuses. In Q-Q5OAUJ4Q the model repeatedly changes the evidence spelling from the actual “quil edge” to “Quill Edge”. The exact quote check correctly rejects that fabricated quote, but the model repeats it on repair and an answerable query becomes clarification. Keep raw source spans separate from normalized identity values and use word/span boundaries rather than weakening evidence validation indiscriminately.

### 6. State is retained, but intent and repair behavior can still fail

The “17 inch” wrong filter propagates into the following Ghoomo price question, and the parser retains browse intent when it should look up/clarify a price. “3 litre wala” extracts the correct capacity but also invents a price-constraint removal, then repeats it during repair. The whole turn is rejected and asks the user again. Another spurious-removal case (“charcoal wali”) succeeds on repair but takes 7.09 seconds; the cooker failure takes 6.59 seconds. Explicit removal authorization must stay enforced, while the extraction contract and repair strategy should avoid repeating unrelated edits.

### 7. Fact verification is narrower than answer verification

`shopping/engine.py:316` validates cited IDs and copied values against catalogue rows. It does not check that all user constraints were represented, that the right records were selected, that comparison targets are complete, or that a selected policy subsection entails the answer. This explains how zero unsupported prices coexists with incorrect recommendations and the one-sided comparison probe. Candidate/plan coverage needs its own validation before answer rendering.

### 8. Some evaluation penalties need judgment

The discount question receives the correct Rs600 discount for the right SKU. The reference additionally requires the Rs399 selling price, causing a 0.90 score. This is useful completeness feedback but weaker evidence of an incorrect answer than the SPF/operator/comparison defects. The other partial-score examples inspected include concrete wrong/extraneous products or insufficiently supported answers, so they should not all be dismissed as reference noise. Do not alter reference labels to increase scores.

## Suggested order

1. Enforce complete comparison targets and verify comparison conclusions.
2. Add requirement-coverage checks before exact search/ranking.
3. Define numeric field semantics, fit comparisons and intent changes across turns.
4. Validate policy-topic support before accepting an unsupported verdict.
5. Improve source-span identity extraction and targeted repair behavior.
6. Add regression tests that inject omitted slots, reversed operators and one-sided target lists, then evaluate fresh independently reviewed questions.

The existing 49 tests exercise fake-model outputs and deterministic behaviors, including complete comparisons, but do not cover these observed incomplete-output contracts sufficiently. Passing them should not be presented as evidence that extraction is complete. LFM remains experimental; its richer-contract failures were measured on V2.0, not this selected V2.1 run.

## Every grouped case

### Dropped explicit product requirements

- Q-LWY12PK8: SPF 50 sunscreen sabse sasta jo stock me ho — score 0.4000; exhaustive_numeric_ranking.
- Q-7QL6AVO5: kashmir willow bat ka rate kya hai — score 0.9100; requested_values_differ.
- Q-B8AO5EPW: wireless mouse 500 se kam me — score 0.9100; matching_options.
- Q-741UXCOR: cheapest hard shell cabin trolley bag? — score 0.4000; exhaustive_numeric_ranking.
- Q-36SGG0EQ: trekora nimbus wave cabin trolley pe warranty hai kya — score 0.9500; unique_or_shared_answer.
- Q-SAU0ORRM: english willow bat sabse sasta kitne ka hai — score 0.4000; exhaustive_numeric_ranking.
- Q-3A1BK8Z0: 4 jar wala mixer grinder dikhao — score 0.9400; matching_options.
- Q-D6K9KQMY: laptop wala backpack chahiye — score 0.9700; matching_options.
- Q-U0ZG8U38: cabin size trolley bag ka price — score 0.9100; requested_values_differ.
- Q-Z739P7NK: Sootli DuneTrek 26 cm kadai induction pe chalegi? — score 0.9500; unique_or_shared_answer.
- Q-B2IWLQZQ: Rasoiya PulsePlus 24 cm kadai induction compatible hai? — score 0.9625; unique_or_shared_answer.
- Q-U74FYCE9: teddy bear kitne ka hai — score 0.4000; requested_values_differ.

### Wrong policy support selection

- Q-5ZSCR0YX: amazon pe same cheez sasti hai, price match karoge? — score 0.0000; policy_gap.
- Q-EAJHV6TK: out of stock wala item pre order kar sakte? — score 0.0000; policy_gap.
- Q-VVGR30B0: dubai me deliver karte ho? — score 0.0000; policy_gap.
- Q-GJMQAF2A: sale me liya tha return hoga? — score 0.4000; policy_quoted_verbatim.

### Reversed numeric comparison

- Q-FMP5SPB4: 17 inch wala laptop aana chahiye — score 0.4000; matching_options.

### Follow-up intent and propagated previous error

- Q-OCQIPLXY: ghoomo wala kitne ka hai — score 0.0000; matching_options.

### Wrong requested attribute

- Q-PIXS6SVK: yatrik sage dash black bag me 15.6 inch laptop aayega? — score 0.8500; unique_or_shared_answer.

### Spurious removal exhausts repair

- Q-O51CGHE7: 3 litre wala — score 0.0000; interpretation_uncertain.

### Incorrectly normalized evidence exhausts repair

- Q-Q5OAUJ4Q: ghar kraft quil edge steel container set price? — score 0.0000; interpretation_uncertain.

### Product description accepted as brand

- Q-QESX84E6: neem face wash kitne ka hai — score 0.0000; no_matching_product.

### Incomplete comparison targets and omitted colours

- Q-RQGDGOTG: padvi astra one blue ya stepzo dune mini blue running shoe, kaunsa sasta hai? — score 0.0000; comparison_target_ambiguous.

### Existence request treated as attribute lookup

- Q-OO16NDEH: IPX7 wala bluetooth speaker hai? — score 0.0000; requested_values_differ.

### Reference asks for extra price alongside correct discount

- Q-G3SQO6UW: rasoiya flux plus steel dabba set pe kitna discount hai — score 0.9000; unique_or_shared_answer.

