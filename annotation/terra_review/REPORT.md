# Terra review of the 150 provisional test answers

This is a source-based AI review, not an official score or human review. Three Terra reviewers independently derived expectations for 50 questions each before inspecting the existing key. Conversations stayed together. The catalogue, store policy and supplied task rules were the evidence sources.

Final verdicts: **139 correct**, **11 need correction**, **0 ambiguous**.

Corrected records: 11. Action changes: 0. Cross-reviewed records: 27. All 150 IDs and structured facts validate. The pre-review key snapshot and source hashes are unchanged.

Ten corrections concern explanatory notes or reference wording. One correction concerns scoring metadata: Q-G3SQO6UW now requires selling price and MRP, which lets the supplied evaluator accept either those values or the equivalent discount. Both valid response forms scored 0.9 with the previous key and 1.0 with the corrected key in a focused evaluator check (`discount_scoring_check.json`). No product values or answer/clarify/refuse labels changed.

The separate reviewed key applies accepted corrections. Unresolved ambiguous records retain their original labels and carry an ambiguity status. All records remain provisional because the official hidden test answers are unavailable.

## Review provenance and limits

All ten first-pass flags were checked by a different Terra reviewer. Sixteen initially correct records received an additional risk-based check. The orchestrator compared independent expectations with the existing key, found the discount representation difference, obtained two Terra confirmations, and verified both equivalent answers with the supplied evaluator. This gives 27 distinct records with a second Terra review.

Batch 02 initially saved 33 expectation records with blank rationale notes. Its original snapshot is preserved as `batch_02/independent_expectations_initial.jsonl`; the reviewer completed those notes after comparison. The initial structured expectations were retained. These are AI-derived expectations and the second-pass samples do not independently recheck all 150 records.

## Findings

## Applied corrections

The user authorized applying the 11 corrections to `annotation/results/test_provisional_truth.jsonl`. The active key now contains the reviewed annotations. The original key is preserved at `annotation/terra_review/original_test_provisional_truth.jsonl`. Details and hashes are recorded in `application.json`.

### Q-NZY9V2L6 — needs_correction

Question: 20000 mah power bank ka price

- The notes incorrectly claim 14 distinct prices; exhaustive filter has 11.

Adjudication: 17 products and 11 distinct prices; price differs; original notes count was 14.

Accepted changed fields: notes

### Q-AMWY5I08 — needs_correction

Question: white earbuds ka price batao

- Notes claim nine distinct prices; two earbuds cost ₹1,049, so there are eight distinct prices.

Adjudication: Nine white wireless earbuds have eight distinct selling prices, including two at ₹1,049; price varies, so clarification remains appropriate.

Accepted changed fields: notes

### Q-7REIEJUB — needs_correction

Question: ok toh mobile stand dikha do

- Reference promises a complete ID list although the shopper-facing text supplies only examples.

Adjudication: The shopper pivots from iPhone to mobile stands. All 30 stands match; the original text gave examples but claimed all IDs were in the list.

Accepted changed fields: reference_answer

### Q-OO16NDEH — needs_correction

Question: IPX7 wala bluetooth speaker hai?

- Reference promises a complete ID list although the shopper-facing text supplies only examples.

Adjudication: Ten Bluetooth speakers have IPX7 rating; original reference gave examples but claimed all IDs were listed.

Accepted changed fields: reference_answer

### Q-3A1BK8Z0 — needs_correction

Question: 4 jar wala mixer grinder dikhao

- Reference promises a complete ID list although the shopper-facing text supplies only examples.

Adjudication: There are 16 four-jar mixers; original reference displayed examples but claimed all IDs were in the list.

Accepted changed fields: reference_answer

### Q-FMP5SPB4 — needs_correction

Question: 17 inch wala laptop aana chahiye

- Notes incorrectly claim the reference lists stock status for all seven products.

Adjudication: Seven 17-inch compatible laptop-compartment backpacks; prose explicitly gives stock for only three.

Accepted changed fields: notes

### Q-H7IWJX25 — needs_correction

Question: Sonique NovaTrek 200 black earbuds full charge hone me kitna time lagta hai

- Notes claim a previous battery question, although no earlier turn exists in this conversation.

Adjudication: Charging duration absent in attributes and description; battery life 50h is different; this is turn 1.

Accepted changed fields: notes

### Q-QESX84E6 — needs_correction

Question: neem face wash kitne ka hai

- Notes say five brands, but the matching brands are Groomex, Glowveda, Silkara and Mistique.

Adjudication: 11 neem face washes from exactly four brands; the original notes said five.

Accepted changed fields: notes

### Q-HTQYHGG9 — needs_correction

Question: mens linen kurta dikhao

- Reference says all IDs are in the shopper-facing list, but it displays only five examples.

Adjudication: Men, linen, Kurtas filter gives 32; candidate reference presents only five examples, so its claim that all IDs are in the list is inaccurate.

Accepted changed fields: reference_answer

### Q-PQ0GVJFN — needs_correction

Question: 1500 ke andar wale?

- Reference says all IDs are in the shopper-facing list, but it displays only five examples.

Adjudication: Turn 2 retains men and linen from turn 1; 16 products cost under ₹1,500; the original text only presented five examples while claiming all IDs were listed.

Accepted changed fields: reference_answer

### Q-G3SQO6UW — needs_correction

Question: rasoiya flux plus steel dabba set pe kitna discount hai

- The existing price plus discount requirements are individually valid catalogue facts but do not implement the scorer’s discount equivalence. A correctly cited discount alone fails the price component; a correct selling price plus MRP fails the discount component. Requiring price_inr and mrp_inr enables the documented alternative that a correct discount alone satisfies both, while also accepting price plus MRP. The reference prose remains correct.

Adjudication: The existing price plus discount requirements are individually valid catalogue facts but do not implement the scorer’s discount equivalence. A correctly cited discount alone fails the price component; a correct selling price plus MRP fails the discount component. Requiring price_inr and mrp_inr enables the documented alternative that a correct discount alone satisfies both, while also accepting price plus MRP. The reference prose remains correct.

Accepted changed fields: required_facts, notes

## Files

- `question_reviews.jsonl`: per-question evidence, initial proposals and adjudications.
- `question_reviews.csv`: compact review table.
- `test_reviewed_provisional_truth.jsonl`: separate reviewed key.
- `batch_*/independent_expectations.jsonl`: independently derived expectations.
- `manifest.json`: original key and source fingerprints.
- `summary.json`: coverage, verdict counts and validation.
