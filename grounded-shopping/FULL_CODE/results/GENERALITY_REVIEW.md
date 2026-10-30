# Generality review — 30 October 2026

## Scope and method

The user requested an independent subagent with fresh context. The reviewer was started without the parent conversation, instructed to inspect runtime code and tests before evaluation reports or reference answers, and prohibited from using OpenCode or changing repository files. It used offline synthetic fixtures/probes rather than model inference. The parent separately reviewed evaluation design, the original task scope and benchmark plumbing. This document combines those findings; it is not a new model-quality benchmark.

Runtime source hashes still match the selected V2.1 run. No runtime changes or reference-label edits were made during this review.

## Assessment

The architecture has general foundations: model-produced structured interpretations, catalogue-derived field vocabularies, application-owned state, exhaustive catalogue filtering, deterministic ranking, source-based rendering and copied-fact checks. There is no question-ID-to-answer table or answer-key read in the inspected runtime path. The concern is adaptive tuning and brittle language/normalization rules, not direct answer-key lookup.

The original task specifies a fixed catalogue and store policy. Configuring that catalogue's fields and values is legitimate. The key generalization requirement is handling new wording, new combinations of requirements and conversations within that fixed scope. Supporting arbitrary future catalogues/policies is a separate portability goal. Hardcoded domain configuration alone does not establish overfitting; the confirmed semantic counterexamples below establish brittleness.

## Parent evaluation findings

### The current scores do not estimate unseen-language performance

Dev questions and the user-created provisional 150-reference set informed repeated changes. The synthetic challenge also informed fixes. Their scores are useful regression evidence, not independent generalization estimates. No code review can quantify the size of statistical overfitting without a genuinely untouched evaluation set.

### New product lines do not establish new language coverage

`FULL_CODE/make_challenge.py:19` excludes previously mentioned product lines, but questions use a few fixed templates: eight exact-title price questions, eight under-minimum budget refusals, eight country-of-manufacture refusals, four OutsideBrand refusals and four material/colour/cheapest conversations (12 turns). There are no policy or comparison questions. This is useful coverage of selected behaviors, but 40/40 does not establish robust paraphrase, negation, numeric relation, mixed-request or conversation handling. Named-entity novelty and language/composition novelty should be assessed separately.

### Alternate-pack benchmark can use the wrong inference data

At `FULL_CODE/benchmark.py:46`, `--pack` changes the question path and later the evaluator's data directory, but the inference subprocess is not passed `--data-dir`. `run.py` therefore uses the default or environment-configured catalogue/policy. A benchmark against a different pack can silently infer against one dataset and score against another. The checked selected run uses the default pack, so this does not establish an error in its reported metrics. It does weaken alternate-data evaluation until fixed.

### Source hashes do not freeze the whole experiment

`FULL_CODE/run.py:91` records source/question hashes, but not catalogue/policy contents or all runtime dependencies/weights in each run's metadata. Existing model-runtime metadata helps, but moving or changing the source data is not detected by the source-change check. Record source-data hashes, resolved paths and effective runtime configuration alongside code/model identity before describing a run as fully reproducible.

## Independent runtime findings

The fresh reviewer ran the existing tests with bytecode/cache writes disabled: **49 passed**. The following probes used synthetic catalogue records and controlled fake-model outputs, without live inference. They establish downstream behavior conditional on a supplied interpretation, not the frequency of live-model mistakes.

### 1. P1: normalization destroys a correctly extracted inequality

**Input:** “Show kettles with capacity at least 1.5 L”. The controlled extraction correctly supplied `capacity_l >= 1.5`, supported by “at least 1.5 L”. The catalogue fixture contained 1.0, 1.5 and 2.0 L kettles.

**Expected:** include the 1.5 and 2.0 L variants. **Actual:** only 1.5 L remained. `normalization.py:315` recognizes a unit, then at line 328 calls `set_constraint()` with its default equality operator. The helper at line 219 removes existing constraints on that field. This overwrites the correct validated interpretation after semantic validation.

**Why it matters for generality:** even perfect model extraction cannot rescue this downstream rewrite. Exact-size examples can pass while minimum, maximum and range compositions fail.

**Change:** preserve validated operators and bounds. Normalize representations without replacing meaning; validate the final effective plan after augmentation. Add minimum/maximum/range invariants across numeric fields.

### 2. P2: the policy shortcut drops product obligations

**Input:** “Does the CloudGo kettle have auto shutoff and what are shipping charges?” The fixture has a known auto-shutoff value and a supported shipping section.

**Expected:** answer both clauses. **Actual:** the product parser is skipped and only policy is answered. `interpretation.py:94` routes a policy keyword directly to policy unless a narrow conjunction/price-or-stock/category expression identifies a mixed request. Product-feature clauses fail that test.

The reviewer also confirmed that “What is the price of the CloudGo kettle 1.5 L including GST?” becomes policy-only because the mixed-request condition requires a conjunction.

**Change:** represent and validate obligations per clause, or let schema-constrained routing consider the complete request. A recognized policy phrase should not establish that every other clause is policy. This is a language-composition bug, not a need for another catalogue or vector retrieval.

### 3. P2: comparison clarification does not preserve the comparison task

**Conversation:** “Compare CloudGo vs OtherGo kettles” followed by “The 1.5 L one”. CloudGo has multiple capacities; OtherGo has a single 1.5 L variant. The first controlled extraction correctly supplies both targets; the second identifies a variant refinement.

**Expected:** resolve the ambiguous CloudGo target and finish comparing with OtherGo. **Actual:** the second response answers only CloudGo's price. `schema.py:108` replaces the stored comparison intent with the delta's lookup intent; the pending-candidate state does not identify which comparison target is awaiting resolution. Relevant comparison handling starts at `engine.py:145`.

**Change:** store the pending operation and unresolved target index/identity, then apply clarification to that target while retaining the other comparison items and task intent. Independent comparison and variant tests do not cover their composition.

### 4. P2: static category aliases override correct supported interpretations

**Inputs:** “bijli wali ketli dikhao” and “Show electric water boilers”. The controlled model correctly maps both to the existing Electric Kettles category.

**Expected:** accept the supported interpretation, or clarify interpretation uncertainty where needed. **Actual:** `interpretation.py:466` sets unsupported_product=true because the wording has no recognized category alias or known product-line anchor. The resulting refusal incorrectly claims catalogue absence.

The dependency originates in category hinting at `context.py:105` and the static alias map at `normalization.py:12`. The map contains 91 categories; that size alone is not a defect. The defect is using absence from the lexical map as evidence that the correctly mapped product type is unsupported.

**Change:** distinguish an uncertain type mapping from verified catalogue absence. Check category evidence semantically and test wording that deliberately avoids alias strings. Avoid merely adding these two phrases to the map.

### 5. Product limitation: unknown requested facts suppress known facts

**Input:** “CloudGo kettle 1.5 L price and country of origin?” The fixture has a known Rs600 price and no origin field. Extraction identifies both requests correctly.

**Actual:** `engine.py:230` takes the requested-field-unknown branch and line 245 renders only the refusal, omitting the known price.

This is a conservative design choice rather than a demonstrated competition-contract violation. A general shopping assistant would be more helpful if it provided the supported price and explicitly stated that origin is unknown. A single top-level action field need not suppress supported facts in the response body. Decide this behavior deliberately and test mixed known/unknown requests.

### 6. Scope limitation: displayed identifiers cannot reliably resolve pending variants

**Input:** “B” after a clarification displaying synthetic pending products [A] and [B].

**Actual:** there is no explicit product-ID selection field or application-owned exact pending-ID resolver. Interpreting B as a product line does not resolve the variant; translating it into an attribute value would fail evidence checks. See `schema.py:54`, `schema.py:60`, `catalogue.py:113` and pending prompt construction at `interpretation.py:117`.

This is an interaction gap, not proof that ordinary colour-based clarification is broken. Exact matching against pending IDs should occur in code and retain the original task state.

### Verification boundary: omitted requirements are still invisible

An additional controlled extraction omitted the waterproof requirement from “Show waterproof running shoes”. The plan passed validation and returned shoes with false or unknown water resistance. This confirms that validating returned slots does not validate coverage of the question. It does not measure how often a live model omits such a slot. `engine.py:316` checks emitted facts against selected records; it does not establish record relevance or complete interpretation.

## What to keep

- Full-catalogue filtering and exact numerical ranking; similarity candidates do not prove membership or uniqueness.
- Catalogue-derived field vocabularies and separation of interpretation from factual rendering.
- Application-owned state, explicit unknowns, source evidence and bounded repair.
- Distinction between absent, false and true attributes.
- Preservation of fuzzy ties and the ability to answer facts shared by multiple matching variants.
- Verbatim policy text with valid subsection IDs.
- Source-change detection and honest response-cache accounting, extending experiment metadata to include source data.

## Recommended direction

1. Fix semantic rewrites, mixed-request routing and comparison-state composition before adding more prompt examples.
2. Define stable behavioral invariants: increasing a minimum capacity cannot introduce smaller products; equivalent category paraphrases must not change support status; adding a policy clause must not delete a product clause; clarifying one comparison target must retain the other target.
3. Add a separate semantic/coverage validator only after the final effective plan is built. A validator placed before the current canonicalizer would approve a correct interpretation that code subsequently corrupts. An LLM validator can assess semantic coverage but should not replace deterministic operator, identity, candidate and comparison checks.
4. Treat language aliases and store configuration as explicit, reviewable configuration. Do not keep widening hardcoded phrase rules in response to isolated benchmark failures.
5. Freeze development expectations and reserve genuinely withheld, independently reviewed paraphrases and compositions. Once inspected for tuning, a set becomes regression data.
6. Measure raw extraction accuracy separately from post-processing accuracy. Correct extraction turned wrong by code is a different failure from a model omission. Also report candidate constraint satisfaction, task completeness and policy support rather than relying only on action agreement or copied-price integrity.

**Conclusion:** the project has a reusable core, but the current interpretation pipeline is too dependent on phrase gates and destructive normalization to claim robust generality. Adaptive benchmark development increases the overfitting risk, but its magnitude cannot be inferred from the reused scores. The confirmed synthetic failures justify simplifying the contracts and preserving meaning before adding model stages or doing more dataset-specific tuning.
