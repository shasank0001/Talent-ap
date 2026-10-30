# V3 implementation and evaluation review

## Decision

V3 has been built as a separate LangGraph tool agent and tested live with Gemma Q4, LFM Q8 and Gemma-understanding/LFM-acting hybrid configurations. **It is experimental and should not replace V2.1.** All 570 supplied evaluation turns and 84 independent V3 turns completed on frozen code. A further 28-turn frozen V2.1 control was run on the same independent questions. No runtime/prompt changes were made during the comparison. Detailed supplied scores and all below-full-credit responses are in `V3_MEASURED_FAILURES.md`, `V3_METRICS.json` and each run's `failures.jsonl`.

| Pipeline | Official dev score (40) | Provisional-reference score (150) | Exact test actions | Test mean / p95 seconds | Unsupported prices |
|---|---:|---:|---:|---:|---:|
| Preserved V2.1 Gemma | 1.0000 | 0.9110 | 141/150 | 1.94 / 2.76 | 0 |
| V3 Gemma | 0.1825 | 0.2324 | 48/150 | 5.17 / 8.27 | 0 |
| V3 LFM Q8 | 0.2965 | 0.2481 | 42/150 | 6.06 / 12.01 | 0 |
| V3 Gemma → LFM | 0.3691 | 0.2994 | 50/150 | 6.14 / 10.02 | 0 |

These are regression measurements: the supplied dev and provisional-reference sets informed prior development. The 150 reference is not official hidden truth. Hybrid has the best primary V3 scores on the supplied sets, but is far below the preserved baseline. V3 full-credit test responses are 21/150 Gemma, 11/150 LFM and 17/150 hybrid; a higher primary score is not the same as more complete answers. The independent task-completion rubric is separate and not directly comparable to this scorer.

Independent parent verification found zero mismatches in the 570 runs' **567 stated prices and 818 structured facts**. There were two handled per-turn model/schema errors (one Gemma test turn and one LFM test turn), and no batch crash. Fact integrity did not establish relevant product selection or complete answers. Test mean input/output tokens were 10,795/418 for Gemma, 14,705/557 for LFM and 12,503/533 for hybrid, compared with V2.1 Gemma's 1,633/190. Model loading is excluded; all per-turn calls are included.

This outcome is evidence about this implementation, tool API, prompts, settings and small models together. It does not establish that agentic shopping architectures or either model are generally incapable. Several failures are fixable implementation contracts rather than model capability alone.

## What was built

- Separate `shopagent/` implementation, with none of V2's category phrase gates or post-validation unit rewrites.
- LangGraph understanding, native function/tool decisions, execution, semantic completion review, bounded correction and final rendering.
- Full-catalogue search handles, data-derived schemas, deterministic filtering/ranking, multi-target comparisons and pending-target state.
- Complete policy tool and code-rendered source quotations; no generated factual answer prose is trusted.
- Three model assignments, using the same tool contracts and execution limits. The hybrid uses Gemma for English understanding and LFM for tool decisions and semantic review.
- Recorded calls, arguments, observations, source/data hashes, usage and state. No answer-key read occurs in runtime inference.
- Seventeen passing synthetic unit/graph tests and clean Ruff checks before freeze. Passing these tests does not establish model accuracy.

The loop permits six decisions, twelve tool calls (one per decision), two completion reviews and two transport/schema attempts per model call. The controller can propose an evidence-based completion after a successful data tool; the model review decides whether another step is required. Native schemas are expanded before being sent to model chat templates. Thinking traces are disabled and each call has a 900-token output budget.

## Independent realistic-shopper challenge

A fresh-context subagent created 28 messages across 13 conversations from the catalogue and policy before seeing V3 or previous dev/test questions/references/results. Questions and expectations were hashed before inference; details were withheld from the implementer until runtime freeze. It then ran all three configurations sequentially and performed an **AI/subagent manual review**, not human evaluation.

| Configuration | Full / partial / failed | Mean response time | Tool errors / turns affected | Exhausted decision budgets |
|---|---:|---:|---:|---:|
| Gemma | 4 / 3 / 21 | 6.64 s | 51 / 13 | 16 |
| LFM Q8 | 1 / 1 / 26 | 9.57 s | 81 / 23 | 25 |
| Gemma → LFM | 2 / 1 / 25 | 10.50 s | 74 / 22 | 22 |

These counts use the tester's deliberately demanding rubric and are not official accuracy. Two Gemma partial grades concern correctly labelled out-of-stock options, rather than false facts; treating those as core-correct answers raises Gemma's count from four to six. A triply-stainless material interpretation was adjudicated separately without modifying frozen expectations. The small AI-authored set is not a population estimate or an independently human-labelled benchmark.

Parent verification independently reproduced the tester's claim audit: **zero mismatches among 80 stated prices and 82 structured facts**, with no unknown cited product IDs. This checks copied claims, not recommendation relevance or omitted requirements.

All 84 turns were written and all source/data hashes matched the frozen implementation. One hybrid turn failed both native-call truncation attempts and fell back to clarification. Other truncations recovered on retry. No batch crash, context-window error or GPU out-of-memory error was observed in the independent runs.

See `../independent_tests/INDEPENDENT_REVIEW.md`, its raw predictions/traces and `IMPLEMENTATION_CONTRACT_ADDENDUM.md` for every reviewed case, exact rubric and provenance.

## Same-question V2.1 control

The frozen V2.1 Gemma control was reviewed using the same AI rubric and adjudications: **5 full / 3 partial / 20 failed**, mean 3.17 seconds, compared with V3 Gemma **4 / 3 / 21**, mean 6.64 seconds. V2.1 wins six per-question comparisons, V3 wins five, and seventeen tie. This small difference is not a statistically established general ranking.

V2.1's full completions were socks catalogue absence and four policy answers; it had no fully completed product search in this deliberately compositional set. V3 Gemma's four full completions were product searches. For example, V2.1 rejected correctly extracted 20,000 mAh because of numeric evidence formatting, dropped an extracted SPF bound during normalization, and mishandled non-PVC/thickness requirements. V3 handled those initial product requests. Both versions failed many later refinements, negations and comparisons.

**The control supports the user's generalization concern:** V2.1's high supplied scores do not automatically extend to novel phrasing and task combinations. It does not establish that V3 is broadly worse on every new task, nor that its new product tools are valueless. V2 is retained because it is substantially better on the supplied target evaluation, not presented as production-ready for arbitrary shopper conversations.

The control uses the same Gemma endpoint/label, temperature 0 and seed 42, but V2 has a 700-token cap versus V3's 900 and different prompts/sampling details/workflows. This is a version control, not a single-variable causal ablation. Conversation errors propagate differently in each version. See `../independent_tests/CONTROL_REVIEW.md` and its 28 separate AI verdicts. The original 84 V3 verdicts and frozen expectations remained unchanged.

## Confirmed failure mechanisms

### 1. The completion contract confuses an unfulfilled desire with a resolved answer

In the supplied Gemma dev run, an exact no-match search for a requested unavailable product was repeatedly rejected because the product was not found, rather than accepted as a supported refusal. This creates loops and generic clarification. The reviewer also sometimes approves an answer despite listing blocking issues. A single `complete` boolean is too ambiguous for valid answer, valid refusal, valid clarification and incorrect interpretation.

**General next change:** represent faithful query interpretation separately from supported terminal outcome; use explicit accept-answer/accept-refusal/accept-clarification/revise verdicts with blocking issues. Enforce consistency rather than trusting one boolean. Do not add product-specific refusal phrases.

### 2. The tool reference API is too easy to misuse, and one validation gate is wrong

Actors put a SKU or product name into a result-handle argument. The current errors can be just a quoted unknown key, offering poor repair guidance. More seriously, LFM IT08 reuses a SKU actually retrieved at IT07 and the code rejects it as not discovered in the conversation. `tools.py:269–275` checks only current-turn `self.used` plus pending candidates.

**General next change:** persist an observed-evidence ledger across turns, distinguish product IDs from result handles in parameter types, constrain references to known handles where possible, and return structured errors with valid reference choices. This is a code/API defect; it should not be attributed to Hindi understanding.

### 3. The completion checker lacks an immutable prior-task snapshot

`agent.py` sends the current question/current understanding/final effective results to review, but not the accepted state before interpretation. If the understanding stage drops prior constraints and resets the task, the checker cannot reconstruct them from those inputs. Hybrid IT16 lost prior non-PVC, minimum-thickness and budget requirements from its review context. The same review also ignored visible current negation/strap requirements; both defects matter.

**General next change:** keep accepted task state separate from proposed state, pass both to validation and commit changes transactionally after acceptance. Preserve a pending task/target explicitly. Do not fix this by adding another pronoun alias list.

### 4. Goal and policy-evidence bookkeeping is incomplete

Goal strings can be generic instruction labels rather than concrete shopper tasks; filters sometimes become separate goals although one search satisfies them together. A single integer goal on a tool result cannot cleanly express that relationship. Out-of-range goal indices are not rejected at execution. Reading policy marks its goal as covered even if no supporting section is ultimately selected.

**General next change:** use stable typed task IDs with explicit requested facts/constraints and many-to-many evidence references. Separate policy-read from policy-answered. Validate ID ranges and goal coverage before doing work, with actionable feedback.

### 5. Tool/query validation is not equivalent to semantic coverage

Missing source quotes repeatedly reject useful refinements; some unchanged inherited constraints are revalidated as if newly introduced. Unknown filter fields can instead become zero matches, falsely resembling a verified no-match search. In other cases an unfiltered search is approved despite visible requirements. The independent test contains an approved wrong-colour/PVC mat and unfiltered sunscreen/earbud lists.

**General next change:** validate new edits against source references while inheriting accepted unchanged filters; enforce field/type/operator compatibility; distinguish unknown field/unresolved identity from genuine empty result. Then review final query coverage against the original request and prior state. Generated English evidence remains fallible and is not an original shopper quotation.

### 6. Comparison and policy capabilities are narrower than ordinary shopper questions

The current compare tool computes price/rating winners but cannot directly produce a capacity comparison or requested numerical difference. The independent kettle conversation wanted both capacities and a price difference; even perfect reference selection would not supply every requested operation. Policy agents often read the document but then search for policy as a product field or fail to select valid sections/terminate.

**General next change:** expose deterministic comparisons of requested supported fields and explicit derivations with provenance. Keep the supplied competition scorer's rupee-arithmetic restrictions separate from product functionality. Provide a clear policy-selection/answer contract and native terminal behavior rather than relying solely on an artificial stop function. These are generic capability/control issues, not reasons to retrieve more policy chunks.

## Model and hybrid interpretation

LFM's English tool decisions also fail: incorrect fields, product/result-ID confusion, repeated rejected calls, unnecessary comparisons and unreliable completion reviews. Gemma preprocessing therefore does not isolate or solve the acting-stage problems. Gemma itself mistranslates some Hindi negations/coreference; the hybrid checker is LFM and cannot independently guarantee that Gemma's interpretation was faithful.

The acting input still includes the original source question and recent questions as well as normalized English. Thus this is **not a clean English-only versus Hindi-only ablation**. A future experiment should use paired language questions and controlled structured handoffs, then separately measure translation, valid tool arguments, query semantics and final task completion. Model-card recommended LFM sampling was used, but thinking was disabled and the 900-token cap caused some failures. Do not generalize these results to all reasoning modes or harnesses.

## Hardware and deployment

Both cached models coexist on the approximately 8 GB RTX 5060 Laptop GPU. Observed GPU allocation during independent testing was 3,792 MiB (about 3.7 GiB); samples remain in `resource_samples.csv`. No weights were downloaded or duplicated. Disk remained close to full, so this build reused installed libraries and cached binaries. The limiting issues observed here are task correctness, tool contracts, repeated inference and latency, not lack of GPU capacity. Timing excludes server/model startup and includes all per-turn model calls.

## Recommendation

Keep V2.1 as the working baseline. Retain V3 as the reproducible experiment. Fix the general contracts above in a separately versioned change with property/interaction tests before further prompt tuning. In particular, do not respond to these failures by adding aliases for the exact independent questions. Any evaluation set used to guide those changes becomes regression data; reserve another genuinely withheld set for the next comparison.
