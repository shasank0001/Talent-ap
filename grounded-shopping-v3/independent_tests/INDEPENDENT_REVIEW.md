# Independent V3 shopper evaluation

This evaluation was authored and reviewed by an independent AI subagent. The per-question labels are AI/subagent manual reviews of recorded answers and traces, not human judgments or a human-validated benchmark.

All 84 requested inference turns completed: 28 messages across 13 conversations for Gemma, LFM, and hybrid, run sequentially. The GPU was released immediately after hybrid finished. No runtime, prompt, frozen question, or frozen expectation was changed during testing. This is a small, deliberately varied independent challenge set; these percentages are not a population estimate or a substitute for the supplied benchmark.

## Results

| Configuration | Full | Partial | Failed | Full completion | Weighted completion | Answer / clarification actions | Median / p95 latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gemma | 4 | 3 | 21 | 14.29% | 19.64% | 9 / 19 | 6.24 / 11.69 s |
| LFM | 1 | 1 | 26 | 3.57% | 5.36% | 3 / 25 | 8.83 / 15.19 s |
| Hybrid | 2 | 1 | 25 | 7.14% | 8.93% | 5 / 23 | 9.73 / 24.28 s |

Full means the shopper's material requirements and question parts were completed. Partial receives 0.5 and failed receives 0 in the weighted score. Each verdict and cause is recorded in `manual_scores.jsonl`; mechanical flags in the three `*_review.json` files are review aids, not semantic scores.

Gemma fully completed IT01, IT03, IT10, IT15. LFM fully completed IT03. Hybrid fully completed IT03 and IT13. All three received partial credit at IT07 for cautious but generic clarification where colour variants were genuinely ambiguous. Gemma also received partial credit at IT12 and IT19 for otherwise correct product criteria with clearly labelled out-of-stock suggestions. These two cases are usability limitations, not false stock claims. Counting these as factually correct product answers would increase Gemma's core-correct count from 4 to 6; it does not fix the other 21 failed tasks.

## What worked

The delivered prices and structured product facts were grounded. Independent checks against the fixed catalogue found **0 mismatches across 80 stated prices and 82 stated facts**, and 0 unknown cited product IDs. These counts audit explicit structured claims, not every possible implication in prose. No model invented a service-centre address or asserted unlisted kettle temperature control. Most failures ended in clarification rather than fabricated factual answers.

All three successfully handled the initial English power-bank request (IT03): capacity at least 20,000 mAh, output at least 18 W, price at most ₹1,500. Gemma also handled the initial Hinglish kettle, sensitive-skin sunscreen, and non-PVC yoga-mat searches. Hybrid ultimately gave a correct defective-earbud exception at IT13 by quoting policies 1.7 and 6.2, with the 30-day window and replacement/refund remedy. The extra warranty sections it quoted were unnecessary but accurate.

Grounded individual facts did not guarantee relevant answers: several “Matching options” lists contained real catalogue products that violated the shopper's requirements.

## Observed failures and trace evidence

### Understanding and conversation state

- **IT02, Gemma and hybrid:** “Unhi mein se 2 saal ki warranty wala dikhao. Delivery ka charge bhi batana.” means “among those, show a two-year-warranty option; also tell delivery charges.” The understander invented **brand Unhi**, chose `operation=new`, and lost the previous kettle search. Gemma additionally searched `warranty_months=2`, not 24. Both final answers were “Please clarify the product or requirement you mean.” No delivery policy was answered.
- **IT16, all configurations:** “Pink aur blue mat dikhana. Carry strap bhi hona chahiye.” was interpreted as asking to show pink/blue, reversing Hindi *mat dikhana* (“do not show”). Hybrid delivered blue mats, including a **PVC 6 mm** mat, despite prior non-PVC and at-least-8-mm requirements. Its reviewer marked the result complete.
- **LFM numeric language:** IT01 reversed *kam se kam* (“at least”) into `capacity_l<=1.5`. IT10 interpreted “500 tak” as 500 units. IT15 turned a price budget into “section/location 800,” and IT17 speculated that maximum 700 referred to garment dimensions. IT12 interpreted “no more than 2000” as battery capacity in mAh rather than budget.
- **IT28, all configurations:** “show another navy running shoe for men in UK 8, within ₹2000” remained restricted to the prior Trailnest EmberTrek model instead of finding a different shoe. A valid available match exists in the frozen reference, but none was recommended.

### Tool actor failures after adequate understanding

- **IT04, Gemma:** understanding correctly retained 20,000 mAh, changed the output minimum to 22.5 W, and excluded green. The actor rebuilt inherited filters with invalid current-source evidence instead of using a prior result as `base`. `capacity_mah` was rejected repeatedly, followed by duplicate-call rejections. Six rounds ended in generic clarification. This is an actor/validation interaction, not an arithmetic failure in the catalogue search.
- **IT07–IT09:** actors repeatedly confuse product IDs with result IDs. Gemma puts product names in `search.base`; LFM and hybrid call `compare(result_ids=[SKU-...])` or `details(result_id=SKU-...)`. These tools expect result references such as `r1`. Hybrid actually found both kettle model families and their facts at IT07, then failed comparison by passing four SKUs as result references. After the user explicitly supplied white ZenFit and grey VegaPlus at IT08, none gave the 1.5 L versus 1.8 L comparison or ₹450 price difference.
- **IT17, Gemma:** the actor used only `material != cotton blend`, rather than `material = cotton`. It delivered a rayon kurti and silk-blend kurtis as “Matching options.” The reviewer approved. Excluding one blend value does not establish the requested cotton material.
- **IT20:** one qualifying non-stick aluminium, induction-compatible, at-least-26-cm pan with a lid exists: `SKU-00Q0E36Q`. Gemma obtained `lid_included=true` for it but rejected the result set because other rows had unknown lid information, then gave no recommendation. Hybrid instead searched unknown `feature`/`features` fields for “induction,” producing false zero-match results.

### Validation defect observed across turns

**LFM IT08** tries `product_id=SKU-8AFUZQU0`, which it had successfully retrieved in IT07. The tool responds “Product ID was not supplied or discovered in this conversation.” This is a concrete false rejection: `shopagent/tools.py` checks `self.used` for the current turn plus a pending result, rather than all observed conversation IDs. The old record still exists in session results. The actor could have searched by brand/line instead, but the “in this conversation” gate does reject an actually observed prior-turn ID. No runtime fix was made during evaluation.

### Reviewer and policy completion failures

- **IT05, Gemma:** a 17-inch, water-resistant, 25–35 L backpack under ₹1,500 has no verified match. The understander omitted laptop fit; the final search omitted both laptop fit and water resistance. It returned 37 “matches” and the reviewer approved. IT06 then widened to 54 results, including a 40 L out-of-stock bag after the user corrected only laptop size to 15.6 inches.
- **IT12, LFM and hybrid:** an unfiltered 78-earbud search was approved despite requested noise cancellation, at least 30 battery hours and budget. The delivered facts were true but the list did not establish the requested constraints.
- **LFM IT10:** the reviewer returned `complete=true` while its nonempty issues explicitly said sensitive-skin suitability was unconfirmed. The final list was SPF-filtered only. Hybrid IT10 was worse: an unfiltered 57-sunscreen list included SPF30 products for the SPF50 request and still received `complete=true`.
- **Policy IT21–IT23:** no configuration answered free shipping at exactly ₹499, COD at exactly ₹10,000 with no surcharge, or the COD refund method/timeline. Traces show product searches for fictitious `order_total` or Air Fryers instead of applying policy. Gemma also repeatedly emitted unknown policy subsection IDs after reading the full policy.
- **IT11 and IT24–IT25:** no configuration completed the opened-sunscreen exception, used-trimmer return, or liquid-damage warranty question. Some read the full policy but then sought `return_policy` or `policy` as product attributes, or treated policy questions as missing catalogue facts. Hybrid IT13 was the sole fully completed policy response in this independent set.
- **No-match/unknown handling:** IT14 socks and IT26 Pune service centre all ended in generic clarification, not a useful no-match or explicit unknown plus support route. The absence of fabricated products/addresses earns grounding credit, but does not complete those requests.

## Technical interruptions versus semantic failures

All three processes exited **0** and wrote 28 predictions, 28 traces and metadata; there was no batch crash, HTTP/API failure, or context-window error observed. Metadata reports `source_changed=false` for all configurations.

- Gemma: 0 model-call errors; 51 tool errors across 13 turns; 5 finish-validation errors; 16 budget-exhausted turns.
- LFM: 1 native-tool-call truncation at IT13, recovered on retry; 81 tool errors across 23 turns; 25 budget-exhausted turns. Its final IT13 failure remained semantic/policy completion failure.
- Hybrid: 5 native-tool-call truncations. IT06 had **two failed attempts** and a handled top-level `ModelError: ValueError: Truncated native tool call`, with fallback clarification and partial error trace. IT11 had two truncations in separate decisions, each recovered on retry. IT13 had one recovered truncation and ultimately answered correctly. Hybrid had 74 tool errors across 22 turns, 2 finish-validation errors, and 22 budget-exhausted turns.

Truncations hit the configured 900-token call limit; no larger limit or retry run was used. Rejected malformed booleans, missing exact evidence, unknown policy IDs and duplicate calls are distinct from model transport/truncation errors. The report does not infer a cause beyond what calls and traces show.

## Reference adjudications and provenance

Frozen questions: SHA256 `d9e8641c9fda5fbd68dbab4f16202779c177cd7e030773fa559902122a649e3b`.

Frozen expectations: SHA256 `0854e491d64a02f5b3ca4101c05bc30b6e93e1cf9e1993e51059e204a3201bf4`.

The test author read only the fixed catalogue and policy before freezing, not supplied dev/test questions, truth answers or previous project results. The implementer was sent counts/hashes while question details were withheld until implementation freeze. Inference used the frozen CLI with native calling, six decision rounds, twelve tool calls and at most two completion reviews, without exposing expectations to the models.

One substantive reference correction is retained in `reference_adjudications.json`: IT19's exact-material “stainless steel” filter was too narrow because **triply stainless steel is an acceptable stainless-steel subtype**. This adjudication is applied in the AI/subagent manual verdict, not merely in commentary about automatic checks: Gemma IT19 is **partial**, with its triply products accepted on material and other core constraints; the sole remaining limitation is the labelled out-of-stock suggestion. LFM and hybrid IT19 remain **failed** because their final answers are generic clarifications. The offline mechanical worksheet still uses the original frozen eligible-ID set (empty at IT19) and can flag the triply SKUs; those raw flags are not semantic verdicts and were not rewritten to hide the reference issue. Frozen files were not rewritten. Availability defaults and IT07's genuine variant ambiguity are likewise documented separately from factual failures.

Machine-readable metrics: `evaluation_summary.json`. Every AI/subagent manual verdict: `manual_scores.jsonl`. Raw evidence: `results/{gemma,lfm,hybrid}.jsonl`, matching `.traces.jsonl` and `.meta.json`. Offline checks can be reproduced with `check_recorded_answers.py` and `summarize_runs.py`; these scripts make no inference calls.
