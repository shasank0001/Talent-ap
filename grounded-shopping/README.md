# R3: Grounded Shopping Assistant

A local CLI shopping assistant using a small model for query interpretation, application-owned conversation state, full-catalogue filtering, deterministic answer/clarify/refuse decisions, and cited templates. No embeddings, vector database, product-description RAG, paid inference or autonomous agent loops are used.

## Current selected version: Gemma V2.1

The parser now receives category-specific field definitions, types, values, aliases and identity candidates. It returns evidence-backed current-turn edits; code retains search state, resolves pending variants, and verifies catalogue facts. Policy selection receives the complete small policy only when needed. The system prompt explains these responsibilities explicitly; its concrete data context is generated from the catalogue.

| Measurement | Gemma V1 | Gemma V2.1 |
|---|---:|---:|
| Official dev score / exact actions | 0.9750 / 39 of 40 | 1.0000 / 40 of 40 |
| Provisional 150-reference score / exact actions | 0.7698 / 119 of 150 | 0.9110 / 141 of 150 |
| Unsupported prices on the 150 questions | 0 | 0 |
| Mean / p95 response time | 1.60 / 2.01 s | 1.94 / 2.76 s |
| Mean input / output tokens | 2292 / 178 | 1633 / 190 |
| Synthetic regression exact actions | 35 of 40 | 40 of 40 |

All 49 unit tests and Ruff lint/format checks pass. These sets informed development, so the scores are regression measurements; the 150 references are provisional. Correct actions do not prove correct answers: 25 of the 150 responses remain below full credit, including omitted constraints and incorrect policy selection. See `FULL_CODE/results/V2_SELECTED_REVIEW.md` for priorities, `V2_SELECTED_FAILURE_ANALYSIS.md` for every such response, and `V2_COMPARISON.md` for all measured versions.

LFM3 Q8 regressed on the common V2.0 contract (dev 0.3550; provisional test 0.3865) and was not rerun after the final V2.1 fixes. Gemma remains the default. `submission/R3_predictions.jsonl` contains the selected V2.1 predictions; `submission/selection.json` records their source hashes and version. Original predictions remain in `submission/v1/`.

## Measured V1 results (retained for comparison)

| Model | Official dev score (40) | Provisional test score (150) | Exact test actions | Test mean / p95 latency | Unsupported prices |
|---|---:|---:|---:|---:|---:|
| Organiser baseline | 0.7315 | 0.6381 | 105/150 | See baseline score report | 0 |
| Gemma 4 E2B Q4_0 | **0.9750** | **0.7698** | **119/150** | 1.60 / 2.01 s | 0 |
| LFM3 1.7B Q8_0 | 0.7175 | 0.5431 | 85/150 | 1.22 / 1.74 s | 0 |

The table above records the original V1 measurements. Updated selected Gemma V2.1 predictions populate `submission/R3_predictions.jsonl`. Both models' 150 answers are retained separately. The test scores compare with the user's own provisional answer key. See `FULL_CODE/results/REVIEW_NOTES.md` for checked examples and interpretation, and `FULL_CODE/results/FAILURE_ANALYSIS.md` for every below-full-credit response. Main remaining failures are spurious/mislabelled parser constraints, lost conversation requirements, and incorrect policy selection; verified price copying does not solve those semantic failures.

## Setup

Use Python 3.11 or newer. From this directory:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r FULL_CODE/requirements.txt
python -m pytest -c FULL_CODE/pyproject.toml FULL_CODE/tests -q
python -m ruff check FULL_CODE
python -m ruff format --check FULL_CODE
```

The supplied data stays outside this repository. The default location is the neighbouring original R3 pack. To move it, set `R3_DATA_DIR` to a directory containing `catalogue.jsonl` and `policy.md`. `.env.example` documents configuration; export variables in the shell (the app does not automatically load `.env`). Inference uses no answer files.

## Models and runtime

- Gemma 4 E2B IT QAT, cached Q4_0 GGUF in the local Ollama cache. Despite E2B in the name, its metadata reports about 4.6B total parameters.
- LiquidAI LFM3-1.7B, **Q8_0**, revision `bad5729bba61d076fff20d2548e62526665af215` from [LiquidAI's GGUF repository](https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF).
- Final benchmarks use llama.cpp **b11982**, commit `8a199ad31`, CUDA 12.8 Linux build, GPU offload, one server slot, 8,192-token context, thinking disabled, temperature 0, seed 42, maximum 700 output tokens per call. LFM3 requires a compatible new runtime; the older local runtime was not used for its final run.

Model downloads and runtime binaries are external to the repository. Use an existing llama.cpp executable or the [official releases](https://github.com/ggml-org/llama.cpp/releases). Run `python FULL_CODE/fetch_lfm.py` to explicitly download LFM Q8 once, with pinned revision, resume support and SHA256 verification. Downloads are not needed at application build/test time. Respect each model's licence. After setup, inference can run offline.

Start one model server in a terminal:

```bash
python FULL_CODE/serve_model.py \
  --runtime /absolute/path/to/llama-server \
  --model-file /absolute/path/to/model.gguf \
  --alias gemma4-e2b-q4_0 --port 8091 \
  --cuda-lib-dir /usr/local/lib/ollama/cuda_v12 --require-gpu
```

For LFM use alias `lfm3-1.7b-q8_0`, its Q8 GGUF and port `8092`. The CUDA directory above is the working location on this machine; adjust it to the libraries required by your binary. `--require-gpu` prevents a silent CPU fallback. Run model benchmarks sequentially for comparable GPU latency. The server listens only on localhost. There are no external accounts, order integrations or payment actions.

## Chat

```bash
python FULL_CODE/run.py --model gemma4-e2b-q4_0 --base-url http://127.0.0.1:8091/v1
```

Type `/reset` to clear conversation state or `/quit` to exit. Each reply prints its action, cited answer, measured milliseconds and server-reported input/output tokens. No fabricated demo results are used.

## Reproduce the benchmark

```bash
python FULL_CODE/benchmark.py --model gemma4-e2b-q4_0 \
  --base-url http://127.0.0.1:8091/v1 --run-id my_gemma_run
python FULL_CODE/benchmark.py --model lfm3-1.7b-q8_0 \
  --base-url http://127.0.0.1:8092/v1 --run-id my_lfm_run
python FULL_CODE/diagnose.py \
  FULL_CODE/results/my_gemma_run FULL_CODE/results/my_lfm_run --out FULL_CODE/results/MY_FAILURE_ANALYSIS.md
```

By default the benchmark uses the neighbouring R3 pack's `evaluate.py`, official 40-question dev truth, and `../annotation/results/test_provisional_truth.jsonl` for the user's 150-question reference. Override `--pack` and `--test-reference` when needed. For inference alone:

```bash
python FULL_CODE/run.py --model gemma4-e2b-q4_0 \
  --questions /absolute/path/to/questions.csv \
  --out /absolute/path/to/predictions.jsonl
```

Every batch produces predictions, per-question extraction/search/state/model traces, and metadata with source hashes. Each model's results directory contains separate official-dev and provisional-test scores and detailed failures. `FULL_CODE/results/FAILURE_ANALYSIS.md` explains all below-full-credit cases. `FULL_CODE/results/experiment_freeze.json` records the runtime-source freeze before test comparison. Early dev iterations are retained as experiments rather than represented as held-out performance.

**The 150 test reference answers are user-created provisional annotations, not official hidden truth.** Agreement scores can reveal issues in either the assistant or the reference. Dev was used for prompt/validation debugging, so its final score is a development result. No answer keys are included in prompts or read by the chat/inference code; only the post-inference scorer/diagnostics read them. No question-ID-to-answer tables exist in the runtime.

The shared prompt and guards were iterated using Gemma on official dev, then frozen for the full Gemma and LFM runs. LFM did not receive separate prompt tuning. This comparison measures the supplied models in this specific common pipeline, not their general capability. Both use greedy decoding for reproducibility; this differs from LiquidAI's general sampling recommendation. The [LFM model card](https://huggingface.co/LiquidAI/LFM3-1.7B) also notes that disabling thinking can be inconsistent. Raw outputs are retained to investigate those effects.

Latency excludes model loading and includes parsing, policy selection when routed, filtering and rendering. Token counts come from the server. There is no paid API charge; GPU/electricity costs are not estimated. Final runs do not replay cached responses. Optional `run.py --cache-dir` is for debugging and explicitly records cache hits and zero new inference usage; never mix replay with live latency claims.

## Architecture

1. Model extracts a schema-validated query plan from the current question and structured state.
2. Vocabulary/unit/phrase guards canonicalize the plan and reject unevidenced numeric filters. Repairs are recorded alongside the raw model output.
3. Code resolves brand/line names conservatively, preserving fuzzy ties, then filters **all** catalogue records using exact fields. Similarity never proves uniqueness. Numeric ranking sees the entire valid set.
4. Multiple options are valid for browsing. For one-item questions, differing requested values cause clarification; shared requested values can be answered. Missing attributes cause refusal, except the explicit missing-warranty policy.
5. Policy questions send the full policy to the model solely for subsection selection. The app quotes selected subsection text verbatim; it never trusts model-written policy facts. Mixed product/policy routing is supported.
6. Templates read prices and facts directly from catalogue records. A final verifier checks canonical facts and citations. Output includes the evaluator's required structured prices/facts as well as prose citations.

The CLI and application state are the working interface. Tests use a fake model and synthetic records to cover ambiguity, exact filters, missing/false/true values, numeric boundaries, state reset/merge, complete comparisons, policy gaps, model outages and price-verification failures.

## V2 prompt, context and state implementation

V2 replaces the flat parser vocabulary with `shopping/context.py`: category hints and catalogue-derived identity candidates select a compact set of field definitions, types, canonical values and aliases. A per-request JSON schema restricts field names and category choices while retaining an explicit `unknown` branch. The parser receives no product prices or stock values; pending variants include their identity/variant attributes for clarification only.

`shopping/interpretation.py` validates the current-turn extraction before it can become a query. Identity spelling must be supported by a shopper phrase. Filter values and numeric conversions need evidence; categorical values assigned to an incorrect field can be relocated when the catalogue supplies one unambiguous applicable field. Explicit unknown brands/values remain requirements rather than being dropped. Boolean feature questions are separated from boolean filters. A detected interpretation inconsistency permits one semantic repair call; unresolved interpretation asks for clarification instead of claiming catalogue absence. The model transport's two-attempt structural/network retry cap remains separate.

Conversation edits are `new_search`, `refine_search`, or `resolve_variant`, with explicit constraint removals. Stored constraints are not revalidated against a later message that never mentioned them; only new edits require current-turn evidence. Elliptical replies retain the active search. A new product category resets unrelated old identity slots, and code restricts a variant reply to the pending candidate IDs. Pure policy questions bypass product extraction and still receive the complete policy in the policy-selector call. A policy turn does not overwrite an active product search.

The V1 source is preserved in `FULL_CODE/results/v1_source.zip`; original V1 prediction/score directories remain unchanged. V2.0 outputs use run IDs `v2_gemma4_e2b_q4` and `v2_lfm3_1_7b_q8`. The final selected Gemma V2.1 run is `v2_1_gemma4_e2b_q4`; LFM was not rerun after the final V2.1 fixes. To reproduce a run, pass a new unused run ID to `benchmark.py`; it refuses to overwrite previous results. Inference metadata records source hashes before the run and rejects results if runtime source files changed during inference.

`python FULL_CODE/make_challenge.py` creates 40 additional synthetic regression questions from the catalogue, including unsupported brands, impossible budgets, missing information and four three-turn conversations. Named product lines exclude mentions in the provided dev/test question text. The generator does not read any answer key. This is a source-derived regression challenge, not an independent official benchmark. V1 and V2 inference can both be scored against its `truth.jsonl` using the supplied evaluator with `--data-dir` pointing to the original pack.

Once V1 failures have informed development, scores against the 150 provisional references are regression measurements. They must not be described as unseen-test generalization. Policy support detection and identity linking still have model-dependent failure cases; this change does not claim to resolve every V1 disagreement.

## Known limitations

- A truthful catalogue fact can still answer the wrong question when extraction or identity resolution is wrong. The verifier proves field values, not semantic interpretation.
- The rule/alias layer handles common catalogue language; unusual transliteration and unfamiliar paraphrases can still fail. It is not a learned multilingual entity linker.
- The product-line key is derived from titles; complex multiword line names and model suffixes can need better resolution.
- Policy citations are validated and text is quoted exactly, but selecting the correct/relevant subsection is still a model task. Extra sections can reduce relevance.
- Multi-turn state depends on correctly detecting refinement versus topic change. Explicit removals are supported, but unfamiliar compound edits can still require clarification.
- Mixed requests have only the competition's single action field; partial answers use a conservative combined action. The score does not independently judge every sentence's relevance.
- A model/runtime error produces an explicit non-guessing response and an error trace. Such failures must not be confused with correct catalogue refusals.

## Originality and AI usage

Application code in `FULL_CODE/shopping`, CLI, benchmark scripts and tests was written for this R3 task with Codex. No OpenCode worker was used for this implementation. The pre-existing `annotation/` directory belongs to a separate provisional-reference process and is not imported by the assistant. The organisers' catalogue, policy, baseline and evaluator remain unchanged in their original folder. Third-party dependencies are pinned in `FULL_CODE/requirements.txt`; llama.cpp and model weights are external dependencies, not copied application code. This is not yet an uploaded competition zip.
