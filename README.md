# Talent AP — Grounded Shopping Assistant

A local shopping assistant built for the Talent AP R3 challenge. It answers product and store-policy questions in English and Hinglish using a catalogue of 5,000 products.

A small language model reads the shopper's request. Python code searches the catalogue, checks prices and facts, and adds source citations. The assistant can answer, ask a follow-up question, or explain when the data cannot support an answer. It remembers preferences such as budget, colour and material during a conversation.

**V2.2 with Gemma is the selected version.** V3 and V3.1 are experiments kept for comparison.

## Project layout

| Folder | What it contains |
|---|---|
| [grounded-shopping/](grounded-shopping/README.md) | Selected V2.2 app, setup guide and earlier results. |
| [grounded-shopping/FULL_CODE/](grounded-shopping/FULL_CODE/) | App code, tests, prompts and evaluation tools. |
| [grounded-shopping/submission/](grounded-shopping/submission/) | Selected predictions and the version-selection record. |
| [grounded-shopping-v3/](grounded-shopping-v3/README.md) | Experimental tool-calling agent, tests and recorded runs. |
| [annotation/](annotation/README.md) | Our own reference answers and review records. |
| [docs/](docs/) | V3 and V3.1 plans, findings and evaluation reports. |
| [Supplied R3 pack](phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant/) | Original data, evaluator, baseline and model documentation. |

## Run the selected app

You need Python 3.11+ and a local model server with an OpenAI-compatible API. The selected setup uses Gemma 4 E2B through MLX on an Apple silicon Mac. Other systems can use a compatible local server, such as llama.cpp.

Run these commands from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r grounded-shopping/FULL_CODE/requirements.txt
```

Model weights and server binaries are not included. Follow the [model setup instructions](grounded-shopping/README.md#how-to-run) to download Gemma and start the MLX server. MLX uses a separate Python 3.13 environment.

Once your server is running, set its URL and model name in the terminal where you will run the app:

```bash
export R3_MODEL_URL="http://127.0.0.1:8081/v1"
export R3_MODEL="/absolute/path/to/gemma-4-e2b-it-4bit"
python grounded-shopping/FULL_CODE/run.py
```

For MLX, `R3_MODEL` must be the path to the served model folder. For another server, use the model ID it accepts and change the URL as needed. These settings are plain environment variables; see [the example settings](grounded-shopping/.env.example).

The supplied data is included at the default path. To use another copy, pass `--data-dir /path/to/data`; the app needs `catalogue.jsonl` and `policy.md`.

Try a question such as `6 mm yoga mat chahiye` or `earbuds ki seal khol di, return ho jayega?`. Type `/reset` to clear the conversation or `/quit` to exit.

### Generate predictions

With the same environment and model server, run:

```bash
python grounded-shopping/FULL_CODE/run.py \
  --questions phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant/data/questions_test.csv \
  --out /tmp/r3-predictions.jsonl
```

This writes predictions, traces and run metadata. The selected submission is already saved in [R3_predictions.jsonl](grounded-shopping/submission/R3_predictions.jsonl).

### Run tests

The app tests use a fake model and synthetic data, so no model server is needed:

```bash
cd grounded-shopping/FULL_CODE
python -m pytest -q
ruff check .
ruff format --check .
```

## Results and limits

Recorded V2.2 scores from the supplied evaluator:

| Evaluation set | Questions | Score |
|---|---:|---:|
| Official development set | 40 | 0.999 |
| Test set with our own reference answers | 150 | 0.876 |
| Separate, frozen evaluation set | 136 | 0.878 |

These are evaluator scores, not percentages of fully correct answers. Development questions were used for debugging. Official test answers are hidden, so the test score is an estimate based on our own answer key. The separate evaluation set was generated from the catalogue and frozen before V2.2 changes. See the [full results and limitations](grounded-shopping/README.md#results) and [selection record](grounded-shopping/submission/selection.json).

Checking copied facts does not guarantee that the assistant understood the shopper correctly. It can still miss a requirement, choose the wrong product, or quote an irrelevant policy section.

V3.1 evaluation stopped after 230 completed turns, with several comparisons unfinished. Its results did not support replacing the selected pipeline. See [V3 findings](docs/V3_RESULTS.md) and [V3.1 findings](docs/V3_1_RESULTS.md). Older reports refer to the version selected at the time.

## Earlier versions

The repository keeps earlier code, predictions and logs for comparison. Git tags preserve these checkpoints:

- `v2.1-baseline`: earlier V2.1 implementation and results.
- `v3.0-experiment`: frozen V3 experiment.
- `v3.1-partial-evaluation`: V3.1 checkpoint with partial evaluation.

Model weights, credentials and local environments are excluded from Git. Inference uses the catalogue and policy; reference answers are used only for evaluation.
