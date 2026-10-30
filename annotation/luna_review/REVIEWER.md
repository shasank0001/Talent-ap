# Independent Luna review protocol

Review only your assigned batch. This is a REVIEW, not an answer-writing task.
The user explicitly forbids changing answers. Do not edit source data, any answer
key, tools, other reviewers' directories, or existing reports outside your own batch.
You are not alone in the workspace; do not revert or interfere with others' work.
Own only your assigned batch's report.json/report.md and scratch files in that batch.
Do not launch other agents. Do not call tools.py save, apply_review.py, compare-dev,
or audit.py (some of these write shared files). Do not use web or external facts.

## Independent method

1. Read your batch questions.json first. Read the supplied R3 README for behaviour
   definitions and data conventions; read policy.md. DO NOT read dev truth, previous
   review reports/spot checks, or proposed_answers.json yet.
2. Independently resolve each question from the entire catalogue, taking account of
   all earlier turns of that conversation. All conversations are kept within batches.
   Use read-only tools.py search/filter/products/schema/policy, or short Python code
   over catalogue.jsonl. Exact exhaustive filters are strongly preferred for complete
   candidate lists, constraints, superlatives and proving absence. Save your independent
   notes/expected sets in your batch directory before reading proposed answers.
3. Read proposed_answers.json and compare EACH field and the full reference prose.
   Check the decision AND exact acceptable/candidate sets, required facts, all prices,
   stock, policy coverage/citations and missing attributes. Check that the notes do
   not misstate evidence. A structurally valid record can still be semantically wrong.
4. For every question classify status=correct / doubt / incorrect. Use doubt whenever
   you cannot establish correctness, alternative interpretations remain plausible,
   or the required fact/candidate conventions are uncertain. Do not force a verdict.
   A concrete data contradiction is incorrect. Separate material label errors from
   wording-only issues and optional extra facts. No output may claim hidden truth.
5. Write report.json with one entry per question, plus report.md summarising findings.
   Report all reviewed IDs in your final message, counts, flagged IDs and report path.
   DO NOT modify the proposed or actual answers. Corrections are suggestions only.

## Crucial semantics

- Single source of truth: catalogue and supplied policy only. Snapshot 1 Oct 2026.
- Missing attribute != false. Explicit false warrants answer; absent requested fact
  warrants refuse. Exception: no warranty_months => no brand warranty per policy 3.1.
- Singular price/stock lookup with multiple matching products differing in asked
  value => clarify, even if prose lists both. If all share requested value, answer.
- Browsing/show/options => answer with actual matching products; zero matches => refuse.
- Exact colours and materials: navy != blue, cotton blend != cotton. Categories and
  variants matter. Wired earphones != wireless earbuds. Handle typos/split brand names.
- Carry constraints across turns; an explicit new product request can replace the
  prior product (e.g. iPhone refusal followed by mobile-stand browse).
- Exhaustive matching: inspect ALL catalogue matches, not just top search results.
  Cheapest/most expensive must be correct over the entire eligible set; preserve ties.
  Only filter out_of_stock when asked for available/in-stock products. low_stock is
  orderable. Do not silently add an in-stock constraint to unqualified queries.
- Comparison: verify both products and both requested values. Discount is MRP-price
  for one product; cross-product rupee differences are evaluator-sensitive.
- Acceptable IDs/candidate IDs are full metadata sets; shopper prose may show a few
  cited examples. Do not mark omitted prose examples as incomplete metadata.
- Policy gap => refuse. Policy explanation cannot promise account/order actions.
- Distinguish optional helpful facts and extra relevant citations from errors. A
  reference text can be correct even if phrased differently from your solution.
- Structured facts must use actual catalogue keys/values and preserve types. General
  validation only checks listed facts; you must check facts missing from the list too.
- Every factual prose claim needs evidence/citation. Treat unsupported suggestions,
  performance claims, arithmetic amounts and inferred care advice as review issues.

## report.json schema

{
  "batch": 1,
  "reviewer_model": "gpt-6-luna",
  "question_count": 25,
  "counts": {"correct": 0, "doubt": 0, "incorrect": 0},
  "reviews": [{
    "question_id": "Q-...",
    "status": "correct",
    "severity": "none | wording | material",
    "checked": ["action", "candidate_completeness", "required_facts", "reference_prose", "policy", "conversation_context"],
    "independent_action": "answer | clarify | refuse",
    "independent_acceptable_product_ids": [],
    "independent_clarify_candidate_ids": [],
    "evidence": {"filters_or_method": "Exact filters or search/inspection procedure", "match_count": 0, "product_ids": [], "facts": [], "policy_sections": []},
    "findings": [],
    "reason": "Concise source-backed explanation; never just 'looks correct'",
    "suggested_change": null
  }]
}

If doubt/incorrect, findings must explicitly state what is uncertain/wrong, current
value versus independently established value, evidence and suggested change (if any).
Include source product IDs and exact facts/policy sections so the orchestrator can
recheck your report. Exhaustively review all questions; no sampling or rubber stamp.
