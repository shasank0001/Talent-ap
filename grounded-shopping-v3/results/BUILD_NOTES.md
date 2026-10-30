# V3 build record

V2.1 is preserved in the separate `grounded-shopping` directory. V3 was authored in `grounded-shopping-v3` and uses the existing cached model servers and installed dependencies. No model weights were duplicated or downloaded. No OpenCode worker was used.

The initial custom JSON-union action protocol exposed schema/repair problems in smoke tests. Native function calling was added after checking both local endpoints and the LFM model-card instructions. Nested parameter schemas are expanded because chat-template tool definitions must expose the actual filter structure. These smoke-test artifacts remain under `results/smoke_*`; they are development experiments, not final benchmark results.

A numeric equality defect (catalogue integer vs model float) was found and fixed in smoke testing, with a regression test. Unit/range handling preserves the validated comparison operators. The final graph has an explicit model completion check after a data-tool operation can support a result; this provides a stop decision without requiring a small model to reliably select a custom stop function. Its decisions are still fallible.

The independent tester prepared and hashed its 28 messages before it saw this implementation. Runtime and data were then frozen in `implementation_freeze.json` before independent inference. No changes to runtime, prompts or references are permitted during the recorded comparison. Supplemental benchmark/report scripts and documentation are outside the inference-source hash set. All three configurations use the same tool contracts, bounds and completion-review mechanism; the hybrid changes model assignment, not catalogue logic.

LFM is run with temperature 0.1, top_k 50 and repeat penalty 1.1, following its general tool-use sampling guidance; Gemma is temperature 0. Both use seed 42 and thinking disabled. This differs from prior V2 greedy LFM measurements. Native function calls preserve assistant/tool messages. Current results describe this specific configured harness, not maximum capability with other sampling, reasoning modes, context sizes or fine-tuning.

The supplied dev and 150 provisional-reference questions are regression material already inspected in prior development. The separate frozen challenge evaluates new compositions and wording, but is AI-authored and source-derived rather than a human-labelled production dataset. Neither its result nor official-dev perfection should be described as a generalization guarantee.
