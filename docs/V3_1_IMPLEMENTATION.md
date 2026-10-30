# V3.1 candidate implementation

The candidate is implemented on `v3.1-contract-fixes`; see [measured results](V3_1_RESULTS.md). The user stopped the long evaluation after 230 completed turns; the full matrix below was planned, not completed. V2.1 source and selected submission remain untouched. V3.0 code/results are preserved by `v3.0-experiment`.

## Implemented contracts

- Compact structured understanding: typed tasks (browse/lookup/rank/compare/policy), category, requested facts and explicit add/replace/remove edits with stable constraint IDs, optional normalized field/operator/value/unit, and original-source provenance.
- Immutable prior-state snapshot, separate proposed working session and atomic commit only after accepted semantic review and deterministic fact verification. Internal failures roll back rather than poisoning later turns.
- Stable task IDs, per-task semantic query-fidelity verdicts and many-to-many selected evidence references. Query faithfulness is judged by the model; code classifies supported terminal outcomes as answer/no-match/unknown/clarification. Valid empty results do not require the desired product to exist.
- One semantic correction opportunity (two reviews), with the existing six decision rounds and bounded transport attempts. Inconsistent verdicts, missing tasks and invalid evidence references cannot commit state.
- Persistent observed-product ledger; explicit distinction between result handles and SKUs; dynamic valid references/field schemas and actionable errors. Unknown filter fields and incompatible types/operators produce errors instead of verified empty sets. Known numeric string representations are compared without changing inequalities.
- Model-understood typed constraints are checked against executed queries where canonical fields are available. Unrepresentable requirements remain for semantic review rather than being guessed by phrase rules.
- Literal quote mismatches are diagnostic warnings, not proof of semantic failure. Review sees the original message, prior/proposed state and actual queries. A copied quote alone was never proof that a filter represented the shopper's meaning correctly.
- Policy-read is separate from policy-answer coverage. Actual selected section IDs or an explicit reviewed policy gap are required. Small policy text is supplied in full when requested; no new RAG infrastructure.
- Comparisons retain requested source-backed fields and preserve supported remaining facts when a target is absent. Derived price-difference functionality is deferred to a separate scorer-compatibility experiment.
- Exact outbound local requests/tool schemas, raw responses, UTC event IDs, full matched-ID lineage, proposed/accepted state and rollback traces are retained, including steps preceding handled errors.
- Additional `hybrid_gemma_review` assignment: Gemma understanding and semantic review with LFM acting; evaluated separately from the original hybrid.

## Validation protocol

38 synthetic unit/graph/model-log tests pass, with runtime/helper Ruff checks clean. Preflight probes were used during implementation and are development evidence only. The frozen main comparison covers all three original assignments on the official 40 dev questions, our provisional 150 references, existing 28-message challenge and new 24-message AI-authored withheld challenge. The alternate reviewer covers dev and withheld challenge only. Tagged V3.0 is also run on the new challenge for paired comparison.

No reference answers enter runtime inference. The 150 references are ours, not official hidden truth. The existing challenge is regression data now. The new challenge is AI-authored/AI-reviewed, not human-labelled population accuracy. Runtime, data, question and reference hashes are frozen before the final comparison. Failures remain visible; no runtime/prompt edits are made during that comparison.

Run a new comparison (requires local model servers and the original local pack data):

```bash
cd grounded-shopping-v3
python evaluate_v31.py --run-id my_new_v31_run
```

It refuses an existing output directory. Initial candidate outputs use `results/v31_contracts/`; exact requests make traces larger than V3.0. GPU samples are recorded separately in `results/v31_resources.csv`.
