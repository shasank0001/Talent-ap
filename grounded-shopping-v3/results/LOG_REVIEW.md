# V3 log review and inspection guide

This is an offline review of the recorded frozen V3 experiment. No model calls, runtime changes or new benchmark tuning were performed. A read-only `inspect_trace.py` helper and three readable example extracts were added to inspect existing logs.

## Main findings

The main observed failure pattern is unsuccessful termination/recovery, rather than price calculation or GPU capacity. Across the three 150-question runs, **302 of 450 model/question executions exhausted the decision or review budget**: Gemma 111/150, LFM 99/150, hybrid 92/150. This is a symptom count, not proof of one common root cause. A turn may stop because the two-review allowance is exhausted even before six decision rounds.

Across those same 450 traces, the recorded tool/finish-validation events include:

| Event type | Events |
|---|---:|
| Exact evidence-quote rejection | 409 |
| Repeated identical tool call rejected | 259 |
| Unknown result reference/key lookup | 94 |
| Policy finishing/selection validation | 22 |

These are event counts, not unique failed questions or accuracy estimates. A single stuck turn can generate several errors. Invalid fields, omitted requirements, and semantically wrong queries may also pass these argument checks, so the counts do not measure every semantic failure.

### 1. Completion/recovery semantics reject legitimate terminal answers

Gemma dev trace line 5 (`Q-Y9NLBBEV`, “maggi noodles 12 pack”) proposes a supported no-match refusal. The reviewer rejects it twice with: “Goal: browse for options/existence failed because count is 0.” The turn ends as generic clarification. The goal of satisfying a product preference is being confused with the validity of explaining catalogue absence.

The opposite failure is also recorded: incomplete or incorrectly filtered results can receive complete=true. The schema permits complete=true together with issues, and the graph trusts the boolean. A future review contract should explicitly distinguish valid answer, valid refusal, genuine clarification, invalid query and execution error, with blockers separate from nonblocking notes.

Readable extract: `log_examples/no_match_rejected.json`.

### 2. The tool API and evidence contract cause loops

Actors confuse catalogue product IDs (`SKU-...`) with result-set handles (`r1`, `r2`), or put product names into `base`/`result_id`. Many errors are bare KeyError strings, which give little repair guidance. Filters repeatedly fail verbatim quote checks, including attempts to restate inherited constraints. Some evidence strings are missing; others are semantically similar paraphrases rather than exact quotes. Repeating an identical rejected call then produces another error and consumes another round.

There is also a confirmed code defect: `shopagent/tools.py:269–275` checks observed IDs using current-turn `self.used` plus pending candidates, despite its error claiming conversation-wide discovery. In independent LFM IT08 (trace line 8), a SKU retrieved at IT07 is falsely rejected. Use a persistent observed-ID ledger and distinct typed references; preserve source provenance for accepted inherited restrictions.

Readable extract: `log_examples/previously_seen_sku_rejected.json`.

### 3. State retention and review context are incomplete

The requirements list appends strings during refinements instead of explicitly replacing/removing earlier requirements. The completion checker receives the current question/current understanding/final query, not the immutable accepted pre-turn task snapshot. State-before is available in the saved log, but is not sent to the checker.

Independent hybrid IT16 (trace line 16) translates Hindi “mat dikhana” into a positive request to show pink/blue, sets operation=new and loses earlier non-PVC/thickness/budget restrictions. The final result is blue-only without the carry-strap requirement; the reviewer approves it. The current negation/strap are visible reviewer mistakes, while the missing earlier constraints also expose the review-payload omission.

Readable extract: `log_examples/negation_state_and_review_failure.json`.

### 4. Understanding, schema and policy handling have additional failures

Hindi negation/coreference and numeric units can be misinterpreted. Unknown filter fields can produce zero matches instead of a query-error status. Policy reads can count as goal evidence before a section actually answers the goal. Comparison supports only price/rating winners, and has no explicit numeric-difference operation. These are distinct model and software-contract problems; see `V3_REVIEW.md` and `../independent_tests/IMPLEMENTATION_CONTRACT_ADDENDUM.md` for source lines and further cases.

The supplied 570 runs had two handled per-turn model/schema failures. There were 16 errored model-call attempts: 11 truncated native tool calls and five schema validation errors. Those are separate from the many tool/finish-validation events and budget-exhausted turns. All 570 output rows were retained; no batch crashed. Prices stayed grounded, but real facts about the wrong products still fail the shopper request.

## Where the logs are

For configuration `gemma`, `lfm`, or `hybrid` and split `dev`/`test`:

- `results/v3_initial/<config>/<split>.jsonl`: delivered action, answer, citations, stated facts/prices, latency and token counts.
- `results/v3_initial/<config>/<split>.traces.jsonl`: original question, interpreted request, state before/after, decisions, tool arguments/result summaries, review verdicts, errors, raw model responses and call usage.
- `results/v3_initial/<config>/<split>/failures.jsonl`: scorer disagreements and below-full-credit answers joined with relevant trace information.
- `results/v3_initial/<config>/<split>/score_details.jsonl`: per-question official-scorer results against the selected reference.
- `results/v3_initial/<config>/<split>.meta.json`: source/data/question hashes and experiment configuration.
- `independent_tests/results/<config>.traces.jsonl`: the separate 28-message challenge traces.
- `results/V3_METRICS.json`: aggregate scores, budget exhaustion, review rejections, model-call errors and timing.

One JSONL line is one question/turn, not one internal model call. The per-turn `calls` and `steps` arrays contain the internal activity. The 150 supplied references are provisional, so a score disagreement is not automatically proof of an application defect.

## Inspect one question

From the `grounded-shopping-v3` directory:

```bash
python inspect_trace.py --config gemma --split dev --question Q-Y9NLBBEV
python inspect_trace.py --file independent_tests/results/hybrid.traces.jsonl --question IT16
python inspect_trace.py --file independent_tests/results/lfm.traces.jsonl --question IT08 --raw
```

Default output summarizes tools, reviews, errors and state. `--raw` includes every recorded trace field and raw model response. The helper reads files only; it does not call models or alter results.

## Logging limitations to fix before the next experiment

The current logs are sufficient to establish the failures above, but they are not a complete wire-level replay:

- Exact outbound prompt messages and dynamically offered function schemas are not persisted per call. Raw model responses are persisted, and prompt source is frozen, but that is not the same as saving each complete request.
- Search logs contain full effective query parameters, match counts and up to five examples, rather than every matching product ID. Frozen data plus code permits reconstruction in many cases; storing matched-ID lists directly would simplify audits.
- Per-call UTC timestamps, stable event/parent IDs and typed error codes are missing; duration and stage are recorded.
- A top-level model error can retain calls and before/after state while losing the earlier graph-step list for that turn.

Add exact request envelopes, event/parent IDs, the immutable prior-task snapshot, full matched-ID sets and structured blocker/error codes in the next version. Preserve the current frozen traces and their measured results.
