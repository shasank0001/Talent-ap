# V3.0 results checkpoint

Recorded on 2026-10-30 from the completed, frozen experiment. **V3.0 is experimental; retain V2.1 Gemma as the selected submission.** This file summarizes existing measurements; no new inference or V3.1 runtime change was made while creating the Git checkpoint.

## Supplied regression evaluation

| Pipeline | Official dev score, 40 | Our provisional-reference score, 150 | Exact test actions | Test mean / p95 latency |
|---|---:|---:|---:|---:|
| V2.1 Gemma | 1.000000 | 0.911017 | 141/150 | 1.94 / 2.76 s |
| V3 Gemma Q4_0 | 0.182500 | 0.232400 | 48/150 | 5.17 / 8.27 s |
| V3 LFM Q8_0 | 0.296500 | 0.248100 | 42/150 | 6.06 / 12.01 s |
| V3 Gemma understanding → LFM acting/review | 0.369062 | 0.299358 | 50/150 | 6.14 / 10.02 s |

These are organiser-evaluator scores, not percentages of fully correct answers. Exact action agreement is also not full answer correctness. The 150 reference answers are ours, not official hidden truth; both supplied sets informed earlier development. Treat these numbers as regression agreement, not independent generalization accuracy. Full-credit V3 test answers were 21/150 for Gemma, 11/150 for LFM and 17/150 for hybrid.

All 570 supplied V3 evaluation turns completed: three configurations × (40 dev + 150 test). There were 16 model-call errors (11 truncated native calls and five schema errors), including two handled per-turn errors; no batch crash. Parent verification found no mismatch in 567 stated prices and 818 structured facts. The evaluator reported zero unsupported prices for all configurations. Correct copied facts did not establish relevant selection or task completion.

## Separate realistic-conversation challenge

A fresh-context subagent prepared 28 messages in 13 conversations before V3 inference, without reading previous questions/references/results. Expectations were frozen before inference. Review was AI-authored and AI-reviewed, not human evaluation. It is a small stress set, not a population estimate. It is now regression data because its failures informed this plan.

| Pipeline | Full / partial / failed | Mean latency |
|---|---:|---:|
| V2.1 Gemma control | 5 / 3 / 20 | 3.17 s |
| V3 Gemma | 4 / 3 / 21 | 6.64 s |
| V3 LFM Q8_0 | 1 / 1 / 26 | 9.57 s |
| V3 hybrid | 2 / 1 / 25 | 10.50 s |

Two Gemma partial grades concern correctly labelled out-of-stock options; accepting those as core-correct changes its full/core-correct count from four to six. See the original rubric/adjudications before comparing counts. V2.1 wins six same-question comparisons against V3 Gemma, V3 wins five, and 17 tie. V2.1 had no fully completed product-search task in this deliberately compositional set; its full completions were one catalogue-absence answer and four policy answers. High supplied scores therefore do not establish broad generalization for V2.1 either.

The independent V3 runs had zero mismatches in 80 stated prices and 82 structured facts; the V2.1 control had zero in 20 prices and 26 facts. The control used different version-specific prompts, workflow and token limits, so it is not a single-variable causal ablation. Total completed evaluation turns: **682 = 570 supplied V3 + 84 independent V3 + 28 V2.1 control**.

## Main observed failures

1. **Wrong completion semantics.** A faithful empty search is rejected as an unfinished shopper goal; correct refusals or clarifications loop instead of finishing. Test decision budgets were exhausted on 111/150 Gemma, 99/150 LFM and 92/150 hybrid turns. These are symptoms with overlapping causes.
2. **State and negation errors.** Prior requirements disappear during refinements; an exclusion can become a positive filter. Review lacks an immutable prior accepted task snapshot and can approve an incomplete query.
3. **Tool/reference contract defects.** Product SKUs are confused with search handles. A current-turn-only check can reject a SKU actually retrieved in an earlier turn. Errors do not consistently tell the actor how to repair a call.
4. **Evidence and query bookkeeping.** Exact source-quote checks reject useful inherited/refined constraints; unsupported fields can look like genuine zero matches. Goals and policy evidence are not reliably linked to completed tasks.
5. **Model handoff and review limitations.** Gemma's English understanding is not a validated structured task contract. LFM can reinterpret it incorrectly and also serves as the hybrid completion reviewer. A boolean approval can coexist with unresolved issues.

Across 450 supplied test traces there were 409 exact-quote rejection events, 259 duplicate-call rejections, 94 unknown-reference/key errors and 22 policy finish-validation errors. These are repeated events, not unique failed-question counts or mutually exclusive causes. Increasing loop budgets alone is not a demonstrated fix.

## Runtime and validation

- Cached Gemma 4 E2B QAT Q4_0 and LFM3 1.7B Q8_0, local llama.cpp b11982; 8,192-token contexts, thinking disabled, 900 output tokens per V3 call.
- Three assignments: Gemma throughout, LFM throughout, and Gemma understanding with LFM acting/review. The hybrid still sees original text/history; it was not an English-only ablation.
- Observed peak GPU usage: **3,792 MiB** on the 8 GB RTX 5060 Laptop GPU with both servers resident. No observed evaluation OOM. This is a measurement at the tested context/concurrency settings, not a capacity guarantee for larger settings.
- Seventeen V3 unit/graph tests and recorded runtime/helper lint/format checks passed. V2 source/selected predictions and V3 frozen runtime/data hashes were verified unchanged.
- Models and raw pack data are local and ignored by Git. No new weights or paid inference were needed for these results.

## Evidence and log access

- [Full review](../grounded-shopping-v3/results/V3_REVIEW.md), [metrics](../grounded-shopping-v3/results/V3_METRICS.json), [below-full-credit analysis](../grounded-shopping-v3/results/V3_MEASURED_FAILURES.md).
- [Validation record](../grounded-shopping-v3/results/VALIDATION.json), [runtime/data freeze](../grounded-shopping-v3/results/implementation_freeze.json), [reference provenance](../grounded-shopping-v3/results/evaluation_reference_manifest.json).
- [Independent review](../grounded-shopping-v3/independent_tests/INDEPENDENT_REVIEW.md), [V2.1 control](../grounded-shopping-v3/independent_tests/CONTROL_REVIEW.md).
- [Log review and three concrete failures](../grounded-shopping-v3/results/LOG_REVIEW.md).
- Raw supplied predictions and per-call traces: `grounded-shopping-v3/results/v3_initial/{gemma,lfm,hybrid}/{dev,test}.jsonl` and `{dev,test}.traces.jsonl`. Each split's subdirectory includes scores and `failures.jsonl`.

For example, from `grounded-shopping-v3/`:

```bash
python inspect_trace.py --config gemma --split dev --question Q-Y9NLBBEV
python inspect_trace.py --file independent_tests/results/lfm.traces.jsonl --question IT08
python inspect_trace.py --file independent_tests/results/hybrid.traces.jsonl --question IT16
```

Existing traces contain model calls, tool arguments/observations and state. They do not persist every exact outbound prompt/tool definition or complete matched ID set, and some top-level errors lose preceding graph steps. The proposed V3.1 logging changes address those gaps without rewriting these frozen logs.
