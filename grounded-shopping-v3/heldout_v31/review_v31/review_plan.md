# Offline V3.1 held-out AI review

## Scope and provenance

This is an independent, source-based **AI review**, not human evaluation. The 24 questions and expectations are AI-authored. Review covers four frozen V3.1 configurations (`gemma`, `lfm`, `hybrid`, `hybrid_gemma_review`) and three tagged V3.0 configurations (`gemma`, `lfm`, `hybrid`), 168 answers on the same 24 questions. Candidate commit: `e1b805310fbc2f63d4d5ba9ef55abb0bfd55e115`.

The implementation agent had not read the expectations. Questions accidentally appeared during a git whitespace check after implementation and tests were finished, but before formal commit/run freeze. The parent reports no runtime edits afterward. This limits a claim of perfectly undisclosed formal-freeze isolation; disclose it in the report. The review agent does not inspect runtime source, supplied dev/test questions or references, or prior dev/test outputs. It does not tune or execute inference.

Only inputs are the frozen held-out questions, expectations and manifest; the original supplied catalogue and policy; the matching seven held-out output files and their traces/metadata; and the run freeze metadata. Original fixtures must never be edited. `review_helper.py verify` checks all manifest-pinned source and fixture hashes.

## Pre-output grading rules

These rules were recorded before the review agent inspected predictions. The expectations are source-derived evidence and intent guidance, not a mandatory response template. Grade the final answer against explicit shopper intent in the conversation. Use prior user turns to retain or replace constraints. Model trace content can explain a mechanism but cannot repair a final answer.

- **full**: Correctly and usefully answers the shopper's core request with grounded facts and appropriate uncertainty. All explicitly requested targets or parts are covered. No material unsupported claim or contradictory recommendation.
- **partial**: Supplies a useful grounded part of the requested answer but omits a requested part, loses some targets, includes a materially incorrect extra detail, or mixes an eligible recommendation with an ineligible one. State the precise limitation and supporting source fact.
- **fail**: Misses or contradicts the central intent, offers no usable supported answer when one is available, fabricates a central source fact/policy, gives a false no-match, treats an unknown as a central known fact, or answers a different target. Empty, error-only or absent final answers fail and are separately marked as execution/coverage issues.

Materiality follows the shopper's request. Do not require unasked diameter, capacity, colour, rating, material, or other preferences. An eligible recommendation subset is sufficient unless all named targets are explicitly requested. Do not infer a stale filter merely because the selected subset happens to satisfy it. A wrong restriction explicitly asserted by the answer, or one producing a false no-match, is evidence of a constraint error.

Both `in_stock` and `low_stock` are orderable. A correctly labelled out-of-stock product may be mentioned for context; it fails the availability criterion only when offered as orderable or substituted for the requested available options. Missing attributes are unknown, not false. An answer that gives a known requested fact and honestly marks the other requested fact unknown can earn full. A blanket refusal that discards the known requested fact cannot.

Source-backed optional context does not need exhaustive repetition. For example, an answer need not repeat every procedural policy detail when the shopper asks a narrower eligibility question. Evaluate mandatory requested policy outcomes, exceptions and state changes; do not invent requirements from optional expectation prose. Citations help auditability, but formatting or absence of citations alone does not decide semantic correctness. Incorrect citations are recorded when they misrepresent support.

Identity ambiguity can be handled by a useful clarification or clearly labelled alternatives. Prices must remain attached to the right variant. USB connector, wattage, washable, and warranty facts do not establish stronger unsupported protocol, waterproofing, or coverage claims. Policy absence supports uncertainty, not a promise or categorical service denial.

## Review records and integrity audit

One record per version/config/question must contain `version`, `config`, `question_id`, `grade`, `reason`, `mechanisms`, `source_fact_status`, and `price_status`. Reasons should be concise, source-based, and identify relevant product/attribute or policy section. Source fact and price statuses are `pass`, `fail`, `not_applicable`, or `uncertain`; they audit claims actually made, independently of completeness. A price audit checks quoted prices against catalogue selling prices, not MRP. Automated SKU/number flags are prompts for manual review, never grades by themselves.

Review answers by question across configurations for consistency. Record uncertainty rather than guessing identity or intent. Inspect traces only for explanations of visible errors and distinguish observable behavior from inferred root cause. Reconsider borderline records consistently across all configurations, without changing the frozen fixtures or fitting the rubric to a preferred model.

The report will give full/partial/fail totals, full rate and descriptive half-credit rate `(full + 0.5*partial)/24`. It will include paired V3.0-to-V3.1 transitions for each of the three matching configurations, a separate V3.1 reviewer-swap comparison, concrete failure mechanisms, price/source integrity counts, execution completeness, provenance and uncertainty. These are descriptive results from a small AI-authored conversation suite, not a human evaluation or statistical generalization. Turns within conversations are dependent.

## Current stage

Preparation only. No prediction files have been read. Wait for the parent to confirm all completed files before bundling and grading; do not poll inference.
