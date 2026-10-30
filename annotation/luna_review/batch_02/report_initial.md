# Luna review — batch 02

Reviewed all 24 questions against the catalogue snapshot and supplied policy. Independent resolutions were saved in [independent_notes.json](independent_notes.json) before opening the proposed answers. No answer/source data was changed.

Counts: **19 correct, 1 doubt, 4 incorrect.**

## Findings

- **Q-UP7IZIQF — incorrect (wording)**: The reference adds “Doosre brands ke running shoes dekh sakte” (“you can see running shoes from other brands”) without naming or citing any matching product. The refusal for Nike is supported by the exhaustive brand= Nike scan (0 matches), but that extra factual suggestion has no product citation.
- **Q-FTJKC20S — doubt (wording)**: The catalogue supports low_stock for SKU-Z64FV2LM. The reference further glosses this as “sirf kuch units bachi hain” (only a few remain), which is the definition in policy 2.5, but policy_sections is empty and no explicit 2.5 citation appears in the reference. This may be covered by the cited stock status plus the supplied policy, but citation completeness is uncertain.
- **Q-B8AO5EPW — incorrect (material)**: The answer lists all seven qualifying wireless mice and their correct prices, and the acceptable product set is complete. However, required_facts is empty although the requested under-₹500 filter and answer prose rely on each listed price. It omits price_inr facts for all seven matching product IDs.
- **Q-PNVLFI30 — incorrect (material)**: The reference explicitly says “Policy 2.5 ke according ise order nahi kar sakte,” but policy_sections is empty. The stock claim is supported by SKU-QZRRH2G5; the cannot-order rule is sourced from policy 2.5 and its structured citation is missing.
- **Q-741UXCOR — incorrect (wording)**: The reference answer correctly identifies SKU-W7V6UM60 at ₹1,759 as the cheapest. The notes incorrectly say SKU-A82ZBDAL at ₹2,079 is the next cheapest; exhaustive price sorting shows SKU-01K822WP at ₹1,859 is second. This is an error in the supporting notes, not in the shopper-facing winner.

## Files

- [report.json](report.json) — structured review for all 24 IDs.
- [independent_notes.json](independent_notes.json) — independently resolved actions, candidate sets, exact methods and facts.
