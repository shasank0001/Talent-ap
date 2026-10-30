# Independent shopper evaluation

The 28 messages in 13 conversations were independently authored by an AI subagent using only the fixed catalogue and policy. Final per-question labels are AI/subagent manual reviews of recorded answers and traces, not human judgments or human-validated evaluation. The supplied development/test questions, truth answers and old project results were not opened. The set was frozen before any model inference; SHA256 hashes and source hashes are in `freeze_manifest.json`.

`questions.csv` is the inference input. Keep `expectations.jsonl` out of model prompts. Cases are sequential within a conversation and independent between conversations. A model must see its own prior responses; do not supply reference answers as history. Reset dialogue state for each conversation/model.

`expectations.jsonl` gives plain-language behavior, exact effective filters and all eligible catalogue IDs for product searches, reference product rows where a named item is queried, and applicable policy section IDs. A product search need not enumerate every matching product. Explicitly labelled alternatives are permitted if no verified match exists; they must not be sold as matches. Clarifying questions can be valid when ambiguity materially affects the answer. Some expectations identify reference preferences; final scoring must distinguish these from factual failures.

`build_frozen_cases.py` is authoring provenance, not part of inference. Do not regenerate or edit the frozen inputs after testing begins. If a reference mistake is discovered, document an adjudication separately with its reason and the original expectation retained.

`check_recorded_answers.py` is strictly offline. It verifies frozen hashes, checks completeness, detects product IDs in answers, and prepares a worksheet with references and mechanical flags. Flags are not semantic verdicts. Title-only matches, labelled alternatives, mixed policy answers, implied unsupported claims, and clarification quality require semantic review. In this evaluation, that review was performed by the AI subagent.

Expected recorded format (one JSON object per line):

```json
{"question_id":"IT01","model":"gemma","answer":"...","trace":{},"latency_ms":0}
```

Run after inference, for example:

```sh
python independent_tests/check_recorded_answers.py independent_tests/gemma_answers.jsonl --output independent_tests/gemma_review.json
```

Report actual observed errors with exact question/answer examples and traces. Separate filter/state errors, retrieval errors, generation errors, policy errors, unsupported factual claims, and correct abstentions. Record endpoint/model identity, run configuration, latency and any timeouts. Coordinate GPU access before each model run. No endpoint inference has been performed at initial freeze.
