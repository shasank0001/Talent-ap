# R3 · Grounded Shopping Assistant (V2.3)

A local chat assistant for Saffron Retail's catalogue that never invents a product, price or policy. A small local model only *interprets* the shopper's words. Code searches all 5,000 products, decides between answer, clarify and refuse, copies every fact from the catalogue or policy, and verifies each citation before replying.

## What it does

Shoppers ask short, often Hinglish questions ("6 mm yoga mat chahiye", "TPE wali 600 ke andar", "earbuds ki seal khol di, return ho jayega?"). For each turn the assistant:

1. answers from the catalogue or policy, citing product IDs or policy sections;
2. asks which variant is meant when several products match and differ in what was asked;
3. refuses when the store doesn't sell the item, nothing meets the constraints, or the data doesn't state the fact.

It keeps conversation state, so budgets, colours and materials carry over between turns. Every reply reports its latency and token use. Interfaces:

- **Pucho, a web app** (React + FastAPI) with a single chat column:
  - natural replies in the shopper's language (English or Hinglish), with verified product cards (stock, price/MRP, rating, key details) and policy citations;
  - out-of-stock products are clearly marked as not orderable, and replies mention stock;
  - one-tap choices when it asks which variant you mean;
  - it asks back instead of refusing when a request names no product type ("kuch accha gift chahiye 1000 ke andar"), then reads the answer together with the original request;
  - it replies to greetings and help questions;
  - for broad searches it talks like a shop assistant. It recommends two picks with real reasons (best rated, lowest price, biggest discount) and asks one useful question at a time, in a natural order (who it's for → budget → style). Options carry real counts, and a tap applies them exactly. It stops asking after two questions, once few results remain, or when told "bas dikha do". "papa ke liye" selects men's without asking. In-stock items come first;
  - when nothing matches, it offers the closest alternatives ("Without colour · 2");
  - a **Products** panel listing the whole catalogue as searchable cards;
  - a **`</>`** switch revealing developer details: per-reply trace, latency, tokens, session report and the wording toggle;
- an interactive CLI chat;
- batch mode, which writes the competition's `submission/R3_predictions.jsonl` (exact catalogue wording).

## How to run

Python 3.11+ for the app. A Mac with Apple silicon for the bundled model server; any OpenAI-compatible local server also works.

```bash
python -m venv .venv && source .venv/bin/activate
python -m pip install -r FULL_CODE/requirements.txt
```

**Data.** Put the R3 pack's `data/` folder (with `catalogue.jsonl` and `policy.md`) anywhere and set `R3_DATA_DIR` to it. See `FULL_CODE/.env.example`; the app reads plain environment variables.

**Model.** Gemma 4 E2B instruction-tuned, 4-bit MLX (`mlx-community/gemma-4-e2b-it-4bit`, Gemma licence). Download it once while online, then everything runs offline:

```bash
python3.13 -m venv .mlx && .mlx/bin/pip install -r FULL_CODE/requirements-mlx.txt
.mlx/bin/huggingface-cli download mlx-community/gemma-4-e2b-it-4bit --local-dir models/gemma-4-e2b-it-4bit
export R3_MLX_MODEL_DIR="$PWD/models/gemma-4-e2b-it-4bit" R3_MLX_PYTHON="$PWD/.mlx/bin/python"
FULL_CODE/serve_mlx.sh            # OpenAI-compatible API on http://127.0.0.1:8081/v1
```

**Web app** (in a second terminal). Build the UI once with Node 20+; the API then serves it on one port:

```bash
cd FULL_CODE/web && npm ci && npm run build && cd ..
python serve_api.py               # open http://127.0.0.1:8000
```

For UI development, run `npm run dev` in `FULL_CODE/web` (it proxies `/api` to port 8000) next to `python serve_api.py`.

**CLI chat** (`/reset` clears the conversation, `/quit` exits):

```bash
cd FULL_CODE && python run.py
```

**Regenerate the submission:**

```bash
cd FULL_CODE && python run.py --questions "$R3_DATA_DIR/questions_test.csv" --out ../submission/R3_predictions.jsonl
```

**Benchmark** (any question set; the organisers' unchanged `evaluate.py` does the scoring):

```bash
python FULL_CODE/benchmark.py --model "$R3_MLX_MODEL_DIR" --base-url http://127.0.0.1:8081/v1 --run-id my_run --pack /path/to/R3_Grounded_Shopping_Assistant
```

## How to run the tests

```bash
cd FULL_CODE && python -m pytest -q && ruff check . && ruff format --check .
cd web && npm test && npm run lint && npm run format:check
```

The 110 Python tests use a fake model and synthetic catalogues, so they run in under a second with no server. They cover:

- exact filters (navy is not blue, cotton is not cotton blend);
- budget boundaries and minimum/maximum bounds;
- negation;
- missing, false and true attributes;
- ambiguity and clarification, including clarifying inside a comparison;
- policy routing;
- unsold product classes;
- model outages;
- price and fact verification;
- the reply-wording verifier (typed prices, wrong counts, uncited brands and product IDs are all rejected);
- the web API (input validation, picking an option).

## Architecture

```text
shopper text ──► interpretation.py ──► validation.py ──► normalization.py ──► catalogue.py ──► engine.py ──► cited reply
                 (Gemma → JSON plan,     (every slot needs     (catalogue-derived    (filter ALL 5,000   (answer/clarify/refuse,
                  schema-constrained)     shopper evidence)     values, units, ops)   rows, exact match)  templates, verifier)
```

| Module (`FULL_CODE/shopping/`) | Responsibility |
|---|---|
| `llm.py` | Bounded calls to a local OpenAI-compatible server with JSON-schema-constrained decoding, timeouts and two attempts; measured tokens and latency. |
| `context.py` | Builds the per-turn schema: allowed categories, that category's fields and values, and identity candidates. The model cannot emit a field the category lacks. |
| `interpretation.py` | Routes policy versus product questions, calls the model, and runs at most one repair. |
| `validation.py` | Accepts a slot only if the shopper's words support it. Invented filters are dropped; misreadings trigger repair. |
| `lexicon.py` + `glossary.json` | Vocabulary derived from the catalogue (category names, field names, attribute values, unit suffixes), plus a short, general English/Hindi glossary. |
| `normalization.py` | Turns typed values, units, budgets and negation into exact constraints without weakening validated bounds. |
| `catalogue.py` | Exhaustive exact filtering and ranking over the full catalogue; similarity is only used to find name candidates. |
| `engine.py` | Answer/clarify/refuse rules, policy quoting, comparison state, rendering, and a final verifier that every price and fact matches a cited record. |
| `schema.py` | Pydantic models for plans and conversation state. |
| `situations.py` | States in code-chosen words what was decided and why ("the catalogue does not state water resistance", "the store does not sell phones"). |
| `responder.py` | Natural wording, verified. Gemma writes the reply using placeholders (`{P1}`, `{P1.price}`); code fills them from the catalogue. Any free-typed number that isn't a cited fact, a wrong match count, an uncited brand or a product ID rejects the wording, and the exact template is shown instead. |
| `dialogue.py` | Web-only follow-ups. When the engine can't tell what the shopper wants, a small model call classifies the message (greeting, help, shopping without a product type, off-topic, unclear) and suggests catalogue categories. Code writes the question back and remembers the request so the next answer completes it. Unsold items are still refused. |
| `guide.py` | Web-only shop-assistant logic, computed from catalogue records. Picks the most useful next question (the field that best splits the current matches, after who-it's-for and budget), builds option chips with counts, picks highlighted products with reasons, and finds the closest alternatives by dropping one requirement. The model only words the reply. |
| `presentation.py` | Builds what the UI shows: reply, product cards, policy citations and clarification choices. |
| `api/main.py` | FastAPI adapter: validated input (length, ID format), restricted CORS, health check; serves the built React app. |
| `web/` | React + TypeScript (Vite) chat UI. It only displays API data and never computes facts. |
| `prompt_templates/` | The two system prompts, as reviewable text files. |

`evaluation/make_heldout.py` builds the frozen held-out set; `evaluation/summarize.py` tabulates results.

## Results

Every score below comes from the organisers' unchanged `evaluate.py`. "Test" uses our own model-generated answer key for the 150 test questions; the official answers are hidden, so treat it as an estimate. "Held-out" is 136 test-style questions generated from the catalogue by code, using product lines that appear in no dev or test question. It was frozen before any V2.2 code was written and never used for tuning.

| Version | Official dev (40) | Test, our key (150) | Frozen held-out (136) | Mean / p95 latency | Mean tokens in / out |
|---|---:|---:|---:|---:|---:|
| Organiser baseline (keywords + rules) | 0.732 | 0.638 | 0.669 | – | 0 / 0 |
| V2.1 (previous selection) | 0.943 | **0.880** | 0.838 | 3.9 / 6.1 s | 1657 / 111 |
| V2.2 | **0.999** | 0.876 | **0.878** | 4.3 / 5.9 s | 1832 / 147 |
| **V2.3 (selected)** | **0.999** | **0.885** | **0.878** | 5.1 / 7.2 s | 1856 / 149 |

Every version has 0 hallucinated prices on every set. Primary score: 1.0 is perfect, and each invented price costs −3. Latency varies between runs on this laptop: an unchanged V2.2 rerun measured 4.9 s mean on test.

**Paired-language set.** 37 shopping intents, each written in English, Hinglish and Devanagari (111 variants), frozen before any V2.3 change (`evaluation/paired/`, run with `evaluation/run_paired.py`). A variant passes when its final search matches the same products as the expected search, takes the right route, and replies in the right language.

| Version | All (111) | English (37) | Hinglish (37) | Devanagari (37) | Intents passing in all 3 |
|---|---:|---:|---:|---:|---:|
| V2.2 | 29 | 13 | 16 | 0 | 0 |
| **V2.3** | **37** | **18** | **19** | 0 | 0 |

What changed from V2.2 to V2.3 (no question got worse on any set):

- **Comparison and negation words apply only to the value beside them**, on the side their grammar allows, never across a number, comma or another value. "at least 1.5 L under 1000" had become price ≥ 1000; "glass, not plastic" had excluded glass too.
- **A feature without a named item is a requirement.** "A backpack with a laptop compartment" stays a filter; only "does <named item> have…" turns it into a question.
- **Product requests next to a policy phrase are kept.** "Recommend a kettle and explain returns" answers both; a policy question that merely names a product stays a policy answer.

What changed from V2.1 to V2.2, and why the scores moved:

- **Removed test-derived rules.** V2.1 hardcoded words that appear only in test questions: an item blacklist (`atta`, `chawal`, `treadmill`…), category aliases (`airdopes`, `dabba set`…), and prompt examples copied from test conversations. They touched 42 of the 150 test questions. V2.2 derives vocabulary from the catalogue (category names, field names, attribute values, unit suffixes) plus a short general glossary that covers every category evenly. On our 150-question key the score is essentially unchanged (0.876 vs 0.880).
- **Fixed general bugs** found by an independent review:
  - "at least 1.5 L" was being turned into "exactly 1.5 L";
  - "not X" was not handled;
  - a policy keyword dropped the product part of a question;
  - clarifying one product in a comparison lost the other;
  - absence from a word list was treated as "not sold".
- **Invented filters are dropped, not escalated.** A filter the shopper never stated no longer forces a failed repair and a generic "please rephrase".
- **Policy section IDs are enforced** by the output schema.

On held-out, V2.2 gains most on unanswerable-attribute refusals (0.50 → 1.00), attribute questions (0.66 → 0.92) and policy answers (0.43 → 0.67).

**Web app wording.** Natural replies for all 40 dev questions: 38 passed verification and 2 fell back to exact wording. One fallback was a real catch (a wrong match count); the other was a false alarm in the count rule, fixed afterwards. Natural wording adds about 1.0 s per reply (median). The engine fixes made while building the UI (ranking intent not carried into a new search; exact selection of a picked option) left benchmark scores unchanged: dev 0.999, test key 0.876, held-out 0.878 (`FULL_CODE/results/mlx_v2_2_1`).

Dev was used for debugging and is a development score. The test key and the held-out set are estimates of hidden-test performance; held-out is the better guide to generality, because nothing was tuned on it.

V2.1, V2.2 and V2.3 ran on the same machine, with the same MLX Gemma 4-bit model and settings (temperature 0, 700 output tokens). Earlier V1/V2.1 numbers measured on llama.cpp are kept in the research repository.

## AI usage

**In the app.** One local model, Gemma 4 E2B instruction-tuned (4-bit MLX), served offline on localhost: no API keys, no cost per query, and no shopper data leaves the machine.

| Where AI is used | Why it is used | Why it is not used elsewhere |
|---|---|---|
| Turning a Hinglish, typo-ridden question into a JSON query plan | Rules alone (the organisers' keyword baseline) score about 0.64. Shoppers misspell and split brand names and mix languages, which a model handles far better. | — |
| Wording the web reply in the shopper's language | Template text is exact but robotic, and shoppers write Hinglish. | The model never states a fact: names and values come from placeholders that code fills, and a verifier rejects any unsupported number, brand, ID or count (the exact template is shown instead). The decision and its reason are fixed by code before the model sees them. |
| Choosing which policy subsection answers a question | Policy questions are paraphrased freely; the full policy is only 30 subsections, so the model reads all of it. The output must be one of the real section IDs. | The model never writes policy text; the app quotes it verbatim. |
| Nothing else | — | Picking an option from a clarification is resolved exactly by product ID, not re-interpreted. Filtering, ranking, the answer/clarify/refuse decision, prices, facts and rendering are all code. Each invented price costs −3, so no model output is ever printed as a fact. |

**Deliberate choices, backed by experiments in the research repository.**

- **Pipeline, not an agent.** We built a LangGraph tool-calling agent (V3/V3.1). With 2–5B models it scored 0.18–0.43 against V2's ~0.9 and was about 3× slower, because small models lose track of multi-step tool loops. A bounded pipeline with code-owned decisions is more accurate, cheaper and easier to audit.
- **Gemma over LFM3 1.7B.** LFM3 failed the structured-output contract far more often (0.39 against 0.89 on the same pipeline).
- **No vector database or embeddings.** Exact catalogue filtering is complete and deterministic; similarity is only used to propose name candidates, never to decide membership.

**AI coding assistants.** Code was written with Codex and Claude Code (Anthropic). Our provisional test answer key was produced by a separate model (DeepSeek via OpenCode) and is never read by the app.

## Pre-built and third-party code

- All application code was written for this hackathon.
- Libraries are pinned in `FULL_CODE/requirements.txt` and `requirements-mlx.txt`: pydantic, rapidfuzz, requests, numpy and pandas (used by the organisers' evaluator), pytest, ruff, mlx and mlx-vlm.
- The organisers' catalogue, policy, baseline and `evaluate.py` are used unchanged and are not included.

## Limitations

- **Test scores are estimates.** Our 150-question answer key was written by another model, which agreed with the official answers on 90% of dev actions. The held-out set is generated from templates, so it tests generality of wording and products but not long multi-constraint requests. On a separate set of 28 long compositional conversations, V2.1 fully completed only 5.
- **Language stability is limited.** On the paired-language set, no intent passes in all three languages. Devanagari passes 0 of 37 (replies come back in English), and recipient wording ("for my father and mother") becomes a hard gender filter. Support is best described as English/Hinglish, with known limits on compositional requests.
- **Interpretation can still be wrong in ways the verifier cannot catch.** The verifier proves that every quoted price and fact is true for the cited product, not that the product is what the shopper meant.
- **The model sometimes misses a requirement.** Code adds typed catalogue values, units, budgets and negations it can see. Requirements outside the catalogue's vocabulary may still be omitted.
- **Policy selection is a model decision.** A wrong but real subsection can still be quoted.
- **Natural wording is checked for facts, not for tone.** The verifier rejects unsupported numbers, names, IDs and counts, but a paraphrase can still be clumsy or slightly vague. The product cards and policy quotes under each reply are the exact source, and the toggle in the header switches to exact catalogue wording.
- **Mixed questions carry one action label.** A turn with both a product and a policy question gets a single combined action.
- **Development history.** V2.1 contained word lists taken from test questions. V2.2 removes them; its rules come from the catalogue, the policy, the dev set and general language only. V2.3's fixes came from an external review and the paired-language set, not from test-question failures.
