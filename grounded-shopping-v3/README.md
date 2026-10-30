# Grounded Shopping V3.1 — bounded tool agent

V3.1 is a separate experimental candidate on `v3.1-contract-fixes`. The selected V2.1 application and submission remain in `../grounded-shopping`. Frozen V3.0 code is recoverable from Git tag `v3.0-experiment`; its original reports and logs remain under `results/v3_initial/`, `results/V3_REVIEW.md` and `independent_tests/`.

**The user stopped evaluation after 230 completed turns.** See [the results and remaining failures](../docs/V3_1_RESULTS.md). Hybrid/challenge comparisons are unfinished.

See [the implementation record](../docs/V3_1_IMPLEMENTATION.md) for changes and evaluation scope. Do not interpret passing unit tests or correct copied prices as proof of relevant recommendations or complete answers.

## Run locally

Use Python 3.11+. Restore the supplied pack's untracked `data/` at the original sibling path, or use `--data-dir`. Inference reads `catalogue.jsonl` and `policy.md`, not reference answers.

```bash
python -m pip install -r requirements.txt
python run.py --config gemma
python run.py --config lfm
python run.py --config hybrid
python run.py --config hybrid_gemma_review
```

Start compatible local llama.cpp b11982 servers first: cached Gemma 4 E2B QAT Q4_0 at `http://127.0.0.1:8091/v1`, and LFM3 1.7B Q8_0 at `http://127.0.0.1:8092/v1`. See the [V2.1 runtime setup](../grounded-shopping/README.md#models-and-runtime) for launch commands. Weights and binaries are external to Git. Both configurations used 8,192-token contexts and thinking disabled; no paid inference, embedding service or vector database is needed.

| Config | Understanding | Tool decisions | Semantic query audit |
|---|---|---|---|
| `gemma` | Gemma | Gemma | Gemma |
| `lfm` | LFM Q8 | LFM Q8 | LFM Q8 |
| `hybrid` | Gemma | LFM Q8 | LFM Q8 |
| `hybrid_gemma_review` | Gemma | LFM Q8 | Gemma |

Type `/reset` or `/quit`. Sessions are in memory; restarting clears them. Hybrid actors retain the original message alongside typed tasks and constraints, so this is not an English-only ablation.

## Execution and verification

LangGraph runs structured understanding → native tool selection ↔ exact execution → semantic audit → verified rendering. Understanding returns typed independent tasks and explicit `add`/`replace`/`remove` constraint edits with stable IDs and source provenance. Normalized field/operator/value/unit slots are optional when the source schema cannot represent a requirement.

Each turn starts with an immutable accepted-state snapshot and a separate working session. Code validates fields, types, operators, references and available typed task constraints. The model audits original wording, prior/proposed state and effective final queries for omitted or reversed requirements. It returns per-task fidelity verdicts and selected evidence IDs. Code determines supported terminal outcomes, verifies facts/citations, renders and commits accepted state. A failed/internal turn rolls back its proposed state; a valid reviewed clarification may preserve pending candidates.

A faithful verified empty result can finish as no-match. An unavailable desired product does not make the query incorrect. Unknown requested facts retain supported known facts. Literal quote mismatches are logged as warnings; semantic review judges meaning from original source context. Neither a copied quote nor model approval alone proves semantic correctness.

Tools provide data-derived schemas, identity suggestions, complete-catalogue filtering, details, full-result ranking, multi-target comparisons, complete policy access and terminal answer/clarification. Result handles refer to complete sets; up to five examples are shown. The persistent observation ledger distinguishes retrieved product SKUs from result handles. An unknown filter field is a repairable error, not catalogue absence. Tool availability uses structural prerequisites rather than irreversible first-intent gates.

Policy text is small and supplied in full when requested. Reading it does not establish answer coverage: selected actual section IDs or an explicit reviewed gap are required. Code quotes source text. Comparisons retain requested supported fields and known facts when another target is absent. Derived rupee differences are deferred to a separate competition-scorer compatibility experiment.

Bounds: six decision rounds, twelve tool calls (one action per round), two semantic reviews (one repair opportunity), and two transport/schema attempts per model call. Output cap is 900 tokens per call. Gemma temperature is 0; LFM temperature 0.1 with top_k 50; repeat penalty 1.1 and seed 42. Exhaustion or model/context errors are recorded as internal failures with a clarification response, not evidence of product absence.

## Tests and frozen evaluation

```bash
python -m pytest -q
python -m ruff check shopagent tests run.py benchmark.py review_results.py evaluate_v31.py
python -m ruff format --check shopagent tests run.py benchmark.py review_results.py evaluate_v31.py
python evaluate_v31.py --run-id my_new_run
```

The candidate has 38 passing synthetic contract/unit/graph/logging tests. The full driver compares Gemma, LFM Q8 and hybrid on 40 official dev questions, our 150 provisional references, the existing 28-message challenge and a new 24-message source-derived challenge. The alternate reviewer runs on dev and the new challenge; tagged V3.0 is also run on the new challenge. All GPU inference is sequential.

The 150 references are our own answers, not official hidden truth. Supplied questions and the existing challenge informed development and are regression sets. The new challenge was AI-authored independently; its question texts accidentally appeared during Git checking after implementation/tests finished but before the formal run freeze. No runtime edits followed that exposure, and the implementer did not read its expectations before inference. Review is AI-based, not human evaluation or population accuracy.

`results/v31_contracts/freeze.json` pins runtime/data and evaluation files; `resume.json` records interruption/restart and the exposure caveat. A desktop interruption stopped the first driver: completed batches were preserved and the incomplete LFM dev attempt archived under `interrupted_attempts/` and rerun. `resume_v31.py` resumes this particular run with hash guards. New runs must use new directories. Never overwrite frozen V3.0 artifacts or change references to fit predictions.

For a single new batch:

```bash
python run.py --config hybrid --data-dir /path/to/data \
  --questions /path/to/questions.csv --out /path/to/new_predictions.jsonl
```

## Logs

Each batch writes predictions, `.traces.jsonl` and `.meta.json`. V3.1 traces retain exact outbound requests/tool schemas, raw responses, usage, UTC event IDs, effective queries, full matched IDs, semantic verdicts, accepted/proposed state and commit/rollback events. Steps preceding handled errors remain available. These local synthetic-shopper logs contain source evidence; keep secrets out of new input/configuration.

```bash
python inspect_trace.py --file results/v31_contracts/gemma/dev.traces.jsonl --question QUESTION_ID
python inspect_trace.py --config gemma --split dev --question Q-Y9NLBBEV
```

The second command inspects original V3.0 defaults. See [the frozen log review](results/LOG_REVIEW.md) for three historical failures. GPU observations are recorded in `results/v31_resources.csv` and `results/v31_resources_resumed.csv`.

Models can still misinterpret language, omit a requirement, select irrelevant policy sections or approve a wrong query. Deterministic verification protects copied source claims, not the completeness or relevance of the shopper response. Evaluation reports must assess those separately.
