# V3.1 update proposal

Status: **candidate implemented; evaluation stopped at user request after 230 completed turns**. See [the implementation record](V3_1_IMPLEMENTATION.md) and `grounded-shopping-v3/results/v31_contracts/` for recorded evidence. Preserve `v2.1-baseline` and `v3.0-experiment`; implement future changes on `v3.1-contract-fixes` in small reversible commits. The selected V2.1 application/submission remains intact. Improvements below are hypotheses to test, not claimed results.

## Intended execution

```text
Shopper message + accepted prior state
    → Gemma proposes typed task edits with original-message evidence
    → code validates types/references and constructs proposed state
    → actor selects tools for those tasks
    → code executes exact catalogue/policy operations
    → semantic checker assesses request coverage and terminal outcome
    → at most one targeted repair
    → code verifies facts/citations, renders and commits accepted state
```

A rejected proposal or internal failure must not silently replace accepted conversation state. A valid clarification may save an explicit pending task/candidate set while preserving accepted constraints. A supported no-match answer completes the turn even though the requested product is unavailable.

## Ordered implementation commits

### 1. Completion outcomes and task coverage

Primary files: `grounded-shopping-v3/shopagent/schema.py`, `agent.py`, `prompts.py`, with focused synthetic graph tests.

Replace the ambiguous completion boolean with explicit outcomes such as `answer`, `no_match`, `unknown_fact`, `clarify` and `revise`, tied to stable task IDs. Keep query faithfulness separate from result availability. Each task receives a verdict, cited evidence and blocking issues. Code rejects inconsistent verdicts such as an accepted answer with a blocker. An empty result counts as no-match only after a valid, faithful query; an invalid field, unresolved identity or tool failure never establishes absence.

Accept a supported refusal/clarification as terminal. Permit one targeted semantic repair, then emit an honest supported outcome or clarification; record internal/budget failure separately. Do not simply increase tool-loop limits or add product-name exceptions.

### 2. Transactional conversation state and typed task edits

Primary files: `schema.py`, `agent.py`, `prompts.py`.

Maintain immutable prior accepted state and a separate proposed state. Gemma proposes `add`, `replace` and `remove` edits against stable task/constraint IDs. Include category/entity intent, requested fields, operators, values, units, polarity, source references and unresolved ambiguities. Apply validated edits rather than append contradictory text. Inherited accepted constraints retain their original provenance; new edits refer to the current original message. Translated English is useful context, not a substitute for original evidence.

Give review the original message plus prior and proposed task state and actual effective queries. Commit state only after validation/acceptance; preserve pending comparison targets and valid clarification state. Test additions, removals, budget changes, excluded colours, numerical bounds and corrections across multiple turns.

### 3. Tool contracts and durable evidence references

Primary files: `tools.py`, `catalogue.py`, `schema.py`, with tool tests.

Distinguish product IDs from result handles. Persist a session observation ledger for previously retrieved SKUs, source evidence and result lineage. Return actionable typed errors containing expected argument kinds and known valid references. Validate catalogue field membership, type/operator compatibility and unit meaning before searching. Unknown fields must produce a repairable error, not an empty match set.

Link evidence to one or more stable task IDs and verify coverage. Keep exact filtering and ranking over complete catalogue/result sets in code. Avoid irreversible tool gates based only on the first intent prediction; allow the actor to repair a mistaken task classification. Deduplicate repeated calls and require a meaningful argument/state change for retry.

### 4. Structured hybrid handoff and policy/comparison completion

Primary files: `prompts.py`, `model.py`, `agent.py`, `tools.py`, `schema.py`.

Pass Gemma's validated task specification to LFM with dynamic schema, valid references and requested outputs. LFM selects the next tool for existing task IDs and proposes explicit repairs when necessary; it should not silently create a competing interpretation. Retain original wording for auditing, especially Hindi/Hinglish polarity and entity names.

Pass the full small policy only to relevant policy steps; no policy vector database is needed. Distinguish reading policy from answering a task. Require actual policy section IDs and support, preserve supported partial answers and return an explicit unknown when policy is silent.

Comparisons retain every target and requested supported field. Verify raw compared values in code. Implement source-backed numerical differences as an explicit product capability, with a separate compatibility setting if the competition scorer disallows derived rupee amounts. Do not mix that behavior change into the first contract-fix measurement.

### 5. Semantic checker and complete diagnostics

Primary files: `schema.py`, `prompts.py`, `agent.py`, `model.py`, `run.py`, evaluation helpers.

Use the model to assess language-dependent query/task coverage, negation, ambiguity and policy relevance. The verdict must cite missing/conflicting task requirements. Code still verifies facts, prices, IDs, valid operators, ranking, section membership and consistent terminal outcomes. A model's approval never replaces those checks.

First measure the contract fixes with the existing model assignments. Then separately test Gemma as the hybrid semantic checker to see whether it catches understanding errors better than LFM. Both models are already resident in the tested setup; reassess latency, token use and peak GPU usage rather than assume improvement.

Save exact local outbound model requests/tool definitions, raw responses, typed errors, UTC event IDs, accepted/proposed state, task verdicts, effective query and full matched-ID lineage. Preserve preceding graph events on handled errors. Keep credentials out of logs. Use new run directories and a new source/config/data freeze; never overwrite V3.0 artifacts.

## Model and code responsibilities

| Decision | Owner |
|---|---|
| Hindi/Hinglish meaning, intent, constraint edits, ambiguity, references to prior tasks | Model proposes; validated against state and source evidence |
| Next tool, relevant policy sections, semantic coverage and repair proposal | Model, under explicit task/tool contracts |
| Filter execution, units/types, complete-set ranking, supported numerical comparisons | Code |
| Product/section IDs, copied facts/prices, evidence lineage and valid references | Code |
| Task status consistency, state commit, retries/budgets and final rendering | Code |

## Measurement and promotion gates

1. Before implementation evaluation, create a new sealed challenge from catalogue/policy sources with no prior question/reference access. Include novel categories, paraphrases, Hindi/Hinglish, negation, refinements, missing fields, valid no-match, policy gaps and multi-target comparisons. Freeze questions, expected behavior and runtime/config hashes before inference. AI-authored review must be labelled as such; keep human adjudication distinct where available.
2. Add targeted synthetic tests for generic contracts: no-match termination; invalid-field errors; previous-turn SKU reuse; retained/removed constraints; pending comparisons; supported policy completion; inconsistent reviewer verdicts; no state mutation after failed proposals. Test properties, not memorized dev question IDs or product-specific answer branches.
3. Evaluate staged changes on the official 40 dev questions, our provisional 150 references and the existing 28-message challenge. Those are all regression sets now. Compare each stage against frozen V3.0 and V2.1 without changing reference answers to fit predictions.
4. Run Gemma-only, LFM Q8-only and Gemma→LFM on the same frozen candidate. Test alternate reviewer assignment as a separate configuration after the initial contract comparison. Run sequentially on the existing GPU; log latency, tokens, truncation/context errors and GPU peak.
5. Report task completion/constraint coverage, action agreement, supported no-match/unknown behavior, false refusals, policy support, fact/citation errors, loops, tool errors and cost/latency separately. Review failures individually with trace links and distinguish code defects, model misunderstanding and reference/rubric uncertainty.
6. Promote only after supported facts/citations remain correct, held-out task completion improves over V3.0 and regression changes versus V2.1 are explicitly reviewed. Report whether V2.1 is still better for competition scoring and whether V3.1 improves novel conversations; do not collapse these into one accuracy claim. Otherwise retain V2.1 and keep the candidate experimental.

The initial implementation should prioritize steps 1–3. They address demonstrated failures shared across languages and products before changing model size, adding retrieval infrastructure or expanding budgets.
