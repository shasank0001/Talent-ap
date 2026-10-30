# V2.1 Gemma independent control review

This is an **AI/subagent manual review**, not human judgment or human-validated evaluation. All 28 V2.1 Gemma control answers and their recorded traces were reviewed offline against the same fixed catalogue/policy, frozen questions/expectations, and existing reference adjudications used for V3. No additional inference was performed. The original 84 V3 verdicts and frozen input files remain byte-identical.

## Result and comparison

| Run on the same independent questions | Full | Partial | Failed | Full completion | Weighted completion |
|---|---:|---:|---:|---:|---:|
| V2.1 Gemma control | 5 | 3 | 20 | 17.86% | 23.21% |
| Frozen V3 Gemma | 4 | 3 | 21 | 14.29% | 19.64% |

The unchanged rubric awards 1 for full task completion, 0.5 for a completed substantial subtask or documented secondary usability limitation, and 0 for failed completion. Generic clarification receives partial credit only where the shopper's request has actual unresolved ambiguity (IT07). Exact per-question verdicts, trace-line references, causes and differences are in `control_scores.jsonl` and `control_scores.csv`.

V2.1 wins **6** per-question comparisons, V3 Gemma wins **5**, and **17** have the same grade. The weighted difference is **one completed-task equivalent out of 28**, or 3.57 percentage points. These are descriptive results on a small challenge set, not a statistically established general ranking.

V2.1's five full completions are **IT14, IT21, IT22, IT23, IT24**: catalogue absence for socks and four policy questions. It has **no fully completed product search** in this set. V3 Gemma's four full completions are **IT01, IT03, IT10, IT15**, all product searches. The control therefore shows both real V3 policy/no-match losses and V3 product-search gains. It does not establish that the preserved baseline handles novel shopping requirements well: V2.1 also fails 20 of 28 messages.

## Exact relative wins and losses

| Question | V2.1 | V3 Gemma | Observed difference |
|---|---|---|---|
| IT01 | Fail | Full | V3 returns eligible non-plastic, auto-shutoff kettles >=1.5 L within budget. V2.1 rejects material substitutions and the auto-shutoff evidence, then asks for rephrasing. |
| IT03 | Fail | Full | V2.1 extracts the correct >=20,000 mAh, >=18 W, <=₹1,500 filters, but rejects numeric 20000 as unsupported by the quoted “20,000 mAh or more.” V3 successfully searches the catalogue. |
| IT10 | Fail | Full | V2.1 correctly extracts sensitive skin and SPF>=50, but its normalized/effective plan drops SPF while adding budget; the delivered list includes three SPF30 products. V3 returns the three eligible SPF50 options. |
| IT14 | Full | Fail | V2.1 explicitly states no matching socks in the catalogue, consistent with the fixed catalogue. V3 searches unrelated categories and ends in generic clarification. |
| IT15 | Fail | Full | V2.1 searches `material < PVC` and normalizes thickness to exactly8mm, then falsely reports no match. V3 enforces non-PVC and thickness>=8mm. |
| IT18 | Partial | Fail | V2.1 quotes the correct exchange policy1.6, but ignores machine-wash product refinement and also quotes irrelevant trimmer6.3. V3 supplies neither a correct refined set nor the exchange answer. |
| IT19 | Fail | Partial | V2.1 rejects triply stainless as unsupported by stainless steel and also rejects spelled-out “a thousand”; no answer. V3 supplies triply stainless pans accepted under the existing adjudication, with a secondary labelled out-of-stock suggestion. |
| IT21 | Full | Fail | V2.1 quotes policy2.1, correctly making exactly₹499 free shipping. V3 gives generic clarification after product searches. |
| IT22 | Full | Fail | V2.1 quotes policy4.2: COD up to₹10,000, serviceable PIN, no fee, cash/UPI. V3 does not answer. |
| IT23 | Full | Fail | V2.1 quotes policy1.5, including COD bank/UPI/store-credit refund and QC/pickup timing. Its 5–7-day statement is explicitly tied to prepaid refunds. V3 does not answer. |
| IT24 | Full | Fail | V2.1 quotes6.3, correctly barring preference return after trimmer use while retaining defect/wrong-item exceptions. V3 does not answer. |

Control wins: **IT14, IT18, IT21, IT22, IT23, IT24**. V3 wins: **IT01, IT03, IT10, IT15, IT19**.

## Same-grade cases and control trace findings

The remaining cases were also inspected, not inferred from the aggregate counts. Trace line numbers equal question numbers in `results/v2_1_independent_control/gemma_traces.jsonl`.

| Question | Both grades | V2.1 control evidence |
|---|---|---|
| IT02 | Fail | A “Delivery” router bypasses the product parser for the entire mixed kettle/warranty/shipping request. Policy selection lists3.1/2.1 but sets `unsupported=true`; output falsely says the policy does not specify the topic. |
| IT04 | Fail | After the failed initial power-bank turn, the refinement loses context; repair becomes Chargers with price>=22.5 and discount>0. Generic interpretation clarification. |
| IT05 | Fail | Final plan omits17-inch fit/orderability and converts25–35L to exact35L. Five purported matches, including OOS, are returned for a request with no verified match. |
| IT06 | Fail | Correction becomes a new search; old water-resistance/budget are discarded, fit uses exact15.6, and the supported backpack type is then marked unsupported because the follow-up lacks a fresh anchor. False no-match. |
| IT07 | Partial | Actual colour ambiguity supports the same partial grade as V3's generic clarification. Trace shows malformed identities and capacity700, so neither run receives credit for successful comparison or targeted ambiguity resolution. |
| IT08 | Fail | Top-level line/brand repair does not repair target brands; ZenFit/VegaPlus remain brands, yielding unresolved_brand and a missing-target refusal. No size or price comparison. |
| IT09 | Fail | Brand evidence from prior turn is rejected; green tea becomes colourgreen and temperature control becomes auto_shutoff. No resolved-product unknown-fact answer. |
| IT11 | Fail | Opened-seal/wrong-item policy question becomes unsupported sunscreen search; a product no-match response does not answer the return exception. |
| IT12 | Partial | Core noise-cancellation/battery/budget constraints are correct. Four shown items are orderable; SKU-AU47O5WQ is OOS. V2.1 prints battery facts only, while V3 explicitly labels OOS. Both receive partial for orderability, but V3 is more transparent; V2.1 does not falsely label the product in stock. |
| IT13 | Fail | Defective-earbud/seal policy query becomes an unfiltered78-earbud list. No exception/remedy answer. |
| IT16 | Fail | Exclusion of pink/blue becomes inclusion; attempted removal of old constraints is rejected twice. Generic clarification. |
| IT17 | Fail | “not sleeveless” becomes sleeve=sleeveless. The resulting no-match is false for the actual request. V3 instead returns wrong materials; both fail. |
| IT20 | Fail | Material/induction/budget/lid become unknown placeholders, product marked unsupported, and no eligible lid-included pan is shown. |
| IT25 | Fail | Trimmer water-damage warranty question becomes unsupported Chargers lookup; no12-month duration/liquid-damage exclusion. |
| IT26 | Fail | Service-centre address becomes unsupported Chargers lookup. No invented address, but no useful unknown/support route. Same failure criterion as V3. |
| IT27 | Fail | V2.1 finds the exact navy EmberTrek and states OOS, a fact the shopper already supplied. It does not answer whether reserve/pay/preorder is allowed. Its identity lookup is more precise than V3's, but neither completes the asked policy task. |
| IT28 | Fail | V2.1 removes the obsolete brand/model and finds the valid ₹899 Padvi option, but drops UK8/budget and presents₹2,499/₹2,639/₹2,799 products as matches. V3 stays attached to the old model and asks for clarification. One correct item does not excuse substantive budget violations; both fail. |

## Grounding, technical results and adjudications

Independent catalogue checks found **0 mismatches in 20 stated prices and 26 stated product facts**, and **0 unknown cited product IDs**. As with V3, real facts about irrelevant products do not establish task completion. Six cited policy sections were rendered across five policy-answer turns; IT18's extra6.3 is correct but irrelevant.

The control has 28 predictions and 28 traces, with 36 model calls. All recorded calls stop normally; no call errors or truncations are recorded. Seven turns end in `interpretation_uncertain`, meaning validation/semantic repair could not establish a valid interpretation; these are distinct from model transport errors. Actions: 11 answer, 10 refuse, 7 clarify. Median latency is **2.84s**, p95 **6.43s**, mean **3.17s**. V3 Gemma's median/p95 are6.24/11.69s under its different orchestration and budget.

The existing **triply stainless** adjudication is applied unchanged: triply stainless is accepted as a subtype for IT19, but the control delivers no product answer, so it remains failed. The frozen empty eligible-ID reference at IT19 is not rewritten. The existing default-availability distinction is retained: IT12 is partial because core product criteria are correct but one OOS option is presented; the control's omission of stock disclosure is explicitly recorded rather than called a false in-stock claim. IT07's genuine ambiguity and IT18's completed policy subtask account for the other partial grades.

## Challenge, official benchmark and sampling limits

This independent set contains 28 deliberately varied messages in13 conversations. Its **AI completion grades differ from the supplied official metric**, so these percentages must not be compared directly to official benchmark scores. Parent reports full V3 Gemma official dev/test scores of0.1825/0.2324 and a preserved V2 baseline historical test score of0.911017. Those supplied results neither predict nor replace this control: V2.1's5/28 independent full completions demonstrate that its high historical score does not generalize automatically to these novel questions. The independent results also do not erase the measured V3 losses on the supplied benchmark. Parent is retaining V2 and not promoting V3.

Both Gemma runs use the same recorded model label/endpoint, temperature0 and seed42. **V2.1 uses a700-token call cap; V3 uses900**, and their prompts, routing, normalization, repair/review stages and tool protocols differ. The V2.1 metadata does not document every sampler field present in the V3 setup; equality of all sampling parameters is not assumed. Each version consumes its own earlier conversation outcomes, so errors can propagate differently. This is a same-question **version control**, not an isolated causal experiment showing which individual design change caused each difference, and it does not justify ranking models outside this sample.

## Reproducibility and unchanged inputs

Input: `results/v2_1_independent_control/gemma.jsonl`, `gemma_traces.jsonl`, `gemma.meta.json` under the V3 directory. Metadata identifies parser2.1, at most one semantic repair, no application cache, no answer-key access,28 predictions and `source_changed_during_run=false`.

Question hash remains `d9e8641c9fda5fbd68dbab4f16202779c177cd7e030773fa559902122a649e3b`; expectation hash remains `0854e491d64a02f5b3ca4101c05bc30b6e93e1cf9e1993e51059e204a3201bf4`. Original V3 `manual_scores.jsonl` remains `acd4967eb2679b7928a65e521a0f8eab12a757433a1386334dd369ffd4a5f696`, and its CSV remains `f65addccf16facdf0f1b3700b0bef32567ece4b513001e4d7d3ccddee2295259`.

Separate outputs: `control_scores.jsonl`, `control_scores.csv`, `control_summary.json`, and this report. `summarize_control.py` is an offline provenance/summary script; it makes no model calls and does not rewrite original V3 scores. The summary records hashes for all three control input files and all protected originals.
