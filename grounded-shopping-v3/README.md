# Grounded Shopping V3 — bounded tool agent

V3 is a separate implementation. The original `../grounded-shopping` V2.1 code, results and selected submission remain unchanged. This version is experimental and has poor measured task completion and regresses on the supplied evaluation; V2.1 remains the working baseline. Both versions struggle on the independent challenge. See `results/V3_REVIEW.md` and `independent_tests/INDEPENDENT_REVIEW.md` for measured outcomes and limitations.

## Run locally

The cached Gemma Q4 server is on `http://127.0.0.1:8091/v1`; cached LFM3 1.7B Q8_0 is on `http://127.0.0.1:8092/v1`. Both must expose the OpenAI-compatible native function-calling endpoint. Existing llama.cpp b11982 servers are reused; weights are not copied into V3. No paid APIs, external search, embeddings or vector database are used at runtime.

```bash
python -m pip install -r requirements.txt
python run.py --config gemma
python run.py --config lfm
python run.py --config hybrid
```

Use `/reset` or `/quit`. The tested environment already has the pinned dependencies installed; a new environment can install them. Each answer includes citations, structured copied facts, total response latency and token counts across all model calls. CLI sessions live in memory; restarting the application clears them.

Configurations:

| Configuration | English understanding | Tool decisions and completion review |
|---|---|---|
| gemma | Gemma 4 E2B Q4_0 | Gemma |
| lfm | LFM3 1.7B Q8_0 | LFM |
| hybrid | Gemma 4 E2B Q4_0 | LFM |

The hybrid carries original names and the normalized English request/goals into the agent. It is not an answer cache or a substitution of Gemma's final answers for LFM's decisions. A misunderstanding can propagate across stages; the review receives the original question too.

## Execution

A LangGraph `StateGraph` runs understanding → tool decision → execution, with conditional loops and a completion review. The model chooses tools; Python executes exact operations. For a successful product-data operation, the controller can propose a result-based completion immediately. The review model then decides whether the evidence addresses the request or another tool step is needed. This avoids relying exclusively on a small model emitting an artificial stop-tool call. The agent can also explicitly call `final_answer` or clarification.

Tools:

- `schema`: category-specific fields, types, canonical values and basic numeric meanings derived from source data.
- `discover`: conservative fuzzy identity hints; these do not establish unique membership.
- `search`: all-catalogue exact filters, with optional base result to retain earlier constraints. Numeric operators are preserved; no phrase scanner rewrites them afterward. Unknown requirements stay explicit and cannot silently produce broader matches.
- `details`: requested facts for a complete result set.
- `rank`: numerical min/max over all matching records, including ties.
- `compare`: at least two independent targets; ambiguous targets are stored for clarification.
- `policy`: the complete small policy with headings and section IDs.
- `final_answer`: cite evidence result handles and actual policy sections; factual prose is rendered in code.
- `clarify`: request a genuine distinction and display cited candidates when available.

Native function schemas are inlined so chat templates receive nested filter definitions, not unresolved schema references. Assistant tool calls and tool-role responses remain in the current-turn message history. Available tools are constrained by model-declared task types and existing evidence (for example, ranking needs a result and comparison needs multiple searches). This is not free-form code execution or SQL generation.

Search handles refer to complete sets; only up to five display examples are sent to the model. Pending comparison state keeps the other targets when one is refined. Known facts are retained even when another requested field is unknown, although the competition's single top-level action is conservative. Policy rendering quotes selected source text. The model does not write product prices or unrestricted factual answer prose.

The semantic review inspects final effective queries, comparison parents, actual tool examples and the source request. It can flag omitted constraints, reversed inequalities, missing targets or policy support. It can also fail or reject correct evidence. The same model performs acting and review in each configuration; approval is not independent proof. Final deterministic checks validate copied values and citations, not the entire semantics of the shopper's question.

## Bounds and model settings

- At most six model decision rounds and 12 tool calls per message; one action is executed per round.
- At most two completion reviews, with a correction opportunity between them when the decision budget permits.
- At most two transport/schema attempts per model call. These are separate from semantic review.
- 900 output tokens per call, server context 8,192 tokens. Context overflow/truncation is an explicit failure, not a valid catalogue refusal.
- Gemma temperature 0; LFM temperature 0.1, top_k 50; repeat penalty 1.1 and seed 42. Thinking traces are disabled for this experiment. LFM's model card notes this can be inconsistent; results describe this configured harness rather than general model capability.
- No response replay cache. Server prompt/KV caching can still operate; actual server-reported usage and measured latency are recorded.

[LFM model and tool-template guidance](https://huggingface.co/LiquidAI/LFM3-1.7B) · [LangGraph graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)

## Verification and evaluation

```bash
python -m pytest -q
python -m ruff check shopagent tests run.py benchmark.py resource_monitor.py
python -m ruff format --check shopagent tests run.py benchmark.py resource_monitor.py
python benchmark.py --run-id my_new_run
```

The benchmark runs all three configurations sequentially on the official 40 dev questions and the 150 test questions, then invokes the organiser evaluator. The 150 reference answers are the user's provisional annotations, not official hidden truth. Those sets have informed earlier development; report them as regression agreement, not independent generalization accuracy. `--pack` explicitly supplies the same data directory to inference and scoring.

An independent fresh-context subagent prepared 28 messages across 13 conversations before V3 evaluation. It did not read prior dev/test questions, reference answers or results, and froze source-derived expectations before inference. Artifacts and its review are under `independent_tests/`. This is a small AI-authored independent challenge, not an official or independently human-labelled benchmark. It becomes regression data once its failures inform development.

`results/implementation_freeze.json` identifies the runtime/data hashes before evaluation and the independent-question hash. Every batch records actual raw calls, tool traces, state, source/data hashes, dependencies, question hash, execution settings and usage. Source or data changes during a batch invalidate its freeze claim. Previous prediction paths cannot be overwritten. No truth/reference file is read by `run.py` or `shopagent/`; only post-inference evaluation reads references.

For an isolated batch:

```bash
python run.py --config hybrid --data-dir /path/to/data \
  --questions /path/to/questions.csv --out /path/to/new_predictions.jsonl
```

## Limits to assess

Understanding can still omit or mistranslate requirements. Models can select an incorrect field, misuse an operator, repeat failing tools or choose irrelevant policy sections. The completion review is fallible and can increase latency. Search identity resolution relies on catalogue title conventions; it is not a general entity linker. Negative filters exclude missing values rather than interpreting absence as false. Policy-based defaults for missing fields are not automatically applied by special-case section-number rules. Partial supported facts can accompany a conservative `refuse` action. Long conversations, large result details and full policy can approach the configured context limit.

The 17 initial unit tests use synthetic records and controlled model outputs. They cover deterministic contracts and graph behavior; they do not estimate live-model language accuracy. Further evaluation findings belong in the result report, not hidden patches to reference answers or the frozen experiment.

## Inspect recorded failures

See `results/LOG_REVIEW.md` for the main logged failure mechanisms and file layout. Use `python inspect_trace.py --config gemma --split dev --question Q-Y9NLBBEV` for a readable single-question trace; add `--raw` for recorded model responses. This helper is read-only and does not run inference.
