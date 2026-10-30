# Talent ap

R3 conversational shopping assistant: local small models interpret shopper requests; catalogue operations and copied facts are verified in Python. This research repository preserves the selected V2.1 application and the separate V3 agentic experiment, including predictions, traces, evaluation reports and provisional annotation provenance.

**V2.1 Gemma remains the selected baseline. V3.0 is experimental and is not promoted.** V3.1 is implemented as a separate candidate on `v3.1-contract-fixes`; its frozen comparison is recorded under `grounded-shopping-v3/results/v31_contracts/`. See [the implementation record](docs/V3_1_IMPLEMENTATION.md) and [completed results](docs/V3_1_RESULTS.md). The long evaluation was stopped at the user’s request after 230 completed turns. Initial checkpoint tags retain the original source unchanged.

## Versions and recovery

| Git reference | Contents / purpose |
|---|---|
| `v2.1-baseline` | Preserved V2.1 code, historical results, selected submission and shared evaluation/annotation tools. |
| `v3.0-experiment` | Adds the frozen V3 experiment, complete recorded evaluation and the V3.1 proposal. |
| `main` | Initial checkpoint containing both application folders and reports. |
| `v3.1-contract-fixes` | V3.1 candidate and its evaluation; started from `v3.0-experiment`. |

Inspect a checkpoint without changing your working branch:

```bash
git show v2.1-baseline:grounded-shopping/README.md
git log --oneline --decorate --all
git diff v3.0-experiment -- grounded-shopping-v3/shopagent
```

To run an old checkpoint, first commit or stash any uncommitted work, then use `git switch --detach v3.0-experiment` (or `v2.1-baseline`). Return with `git switch v3.1-contract-fixes`. For a rollback on a shared branch, use `git revert <change-commit>` to preserve history. Data and models are ignored, so Git does not back them up or restore them.

The pre-existing `grounded-shopping/.git` had no commits or remote. Its metadata was preserved locally at `.git/local-backups/grounded-shopping-unborn.git` when this root repository was initialized. Both application folders are ordinary tracked directories, not submodules. That metadata backup is local; all application source is pushed to GitHub.

## Layout

- [`grounded-shopping/`](grounded-shopping/README.md): selected V2.1 implementation and submission; includes historical V1/V2 results.
- [`grounded-shopping-v3/`](grounded-shopping-v3/README.md): LangGraph tool agent, three model configurations, frozen results and independent challenge/control.
- [`docs/V3_RESULTS.md`](docs/V3_RESULTS.md): measured outcomes, failure mechanisms and pointers to raw logs.
- [`docs/V3_1_PLAN.md`](docs/V3_1_PLAN.md): proposed updates, ownership of model/code decisions and validation gates.
- [`annotation/`](annotation/README.md): our provisional answer references and review provenance; not official hidden truth or inference inputs.
- `phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant/`: supplied evaluator, baseline and model setup documentation. Its `data/` is intentionally untracked.

## Local setup

Use Python 3.11+. Restore the original supplied pack's `data/` to the directory below before running either application:

```text
phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant/data/
```

Inference needs `catalogue.jsonl` and `policy.md`. Regression evaluation additionally needs the original question files and official dev truth. The 150-question comparison uses `annotation/results/test_provisional_truth.jsonl`; it is our own reference, not an official answer key. Supplied raw data, model weights, credentials, environments and redundant generated ZIPs are excluded from Git under the participant guidelines. Existing result logs include derived source evidence needed to inspect evaluations; this repository is private.

For V3:

```bash
cd grounded-shopping-v3
python -m pip install -r requirements.txt
python run.py --config gemma
# Alternatives: --config lfm / --config hybrid
```

Start compatible local llama.cpp servers first: Gemma 4 E2B Q4_0 on `http://127.0.0.1:8091/v1` and LFM3 1.7B Q8_0 on `http://127.0.0.1:8092/v1`. See the application READMEs for model/runtime setup and alternative data paths. Model weights and server binaries are not bundled. Existing manifests retain original absolute paths as historical provenance; a clone elsewhere must set its local data paths when running new evaluations.

The repository keeps research versions together. Prepare the competition's required `FULL_CODE/` and `submission/` layout separately when packaging a selected version.
