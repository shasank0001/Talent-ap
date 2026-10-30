# Luna review of the 150 provisional test answers

> **Subsequent update:** The user authorized fixes to the four uncited alternative suggestions. Those four reference answers are now corrected; all other answer fields and records remain unchanged. The two notes issues and the optional policy citation have also been corrected with subsequent user authorization; see `applied_supporting_note_fixes.json`. See `applied_four_citation_fixes.json`. The review and checksum statements below describe the earlier read-only review.

Six `gpt-6-luna` reviewers independently checked batches of 26, 24, 25, 25, 25 and
25 questions. Conversations were kept together. Each reviewer saved independent
catalogue/policy resolutions before inspecting the proposed answers. The orchestrator
then checked the reports, flagged findings and source evidence.

**No answers were changed.** SHA-256 checks confirm the original answer keys and
provided data are identical to their state before this review.

## Result after orchestrator review

No confirmed error was found in the 150 action decisions, selected products or
requested prices. All 150 action decisions agree with the independent reviews.
The review found four minor citation issues and two supporting-note issues.
This is independent review, not access to the official hidden answer key.

| Question | Confirmed issue | Proposed correction, not applied |
|---|---|---|
| Q-ZKZ3H35O — Philips trimmer | Correct refusal, but optional other-brand trimmer offer lacks a product citation | Remove offer or cite e.g. SKU-0AFIYF7O |
| Q-UP7IZIQF — Nike shoes | Correct refusal, but optional other-brand shoe offer lacks a citation | Remove offer or cite a matching product |
| Q-OKUPNJN8 — Prestige cooker | Correct refusal, but optional other-brand 5 L cooker offer lacks a citation | Remove offer or cite e.g. SKU-LTW2KIV3 |
| Q-YCTUW153 — college laptop | Correct refusal, but optional backpack/accessory offer lacks a citation | Remove offer or cite a matching product |
| Q-741UXCOR — cheapest hard-shell cabin trolley | Winner at ₹1,759 is correct; notes incorrectly identify the second-cheapest item | Notes should say SKU-01K822WP at ₹1,859, rather than SKU-A82ZBDAL at ₹2,079 |
| Q-LWY12PK8 — cheapest available SPF50 sunscreen | Winner at ₹249 is correct; notes describe an in_stock-only filter | Availability method should include low_stock, using stock_status != out_of_stock |

## Doubts and rejected flags

- Q-FTJKC20S: the reviewer doubted whether “only a few units left” needs an additional
  policy citation. The product explicitly has `low_stock`, and policy 2.5 defines it.
  The wording is supported; citing 2.5 explicitly is an optional clarity improvement.
- Q-OKUPNJN8: the doubt is the confirmed minor alternative-citation issue above.
- Q-B8AO5EPW: a material-error flag was withdrawn. This is a browsing/filter question;
  `required_facts: []` is consistent with the official dev examples. All seven exact
  matching wireless mice under ₹500 are in the proposed set.
- Q-PNVLFI30: a flag was withdrawn. The prose already cites Policy 2.5. A truth key's
  `policy_sections` identifies required policy targets; it is not the prediction's
  exhaustive `cited_policy_sections`. The requested stock status is correctly stated.

Raw final reviewer statuses are 144 correct, 4 incorrect and 2 doubt. The four
“incorrect” statuses concern wording or notes, not wrong product/price/action results.
The orchestrator's adjudication above separates these categories consistently.

## Additional checks

- Fifty-five concrete facts in the reviewers' evidence were checked against the
  catalogue with no value mismatches.
- All independent candidate/acceptable sets agree except one harmless difference:
  Q-LUUDDHXJ is a missing-attribute refusal whose proposed key includes the known
  product as contextual evidence. The reviewer uses an empty acceptable set;
  refusal scoring does not depend on this field.
- The orchestrator caught a copied product ID in reviewer 1's report for Q-B12NSYC9.
  The reviewer corrected its report after checking the source; the answer key already
  contained the correct Tanvika kurta ID. Initial reports are preserved.
- Six `answer_stock` question-type values are outside the supplied README taxonomy.
  Normalising them to `answer_lookup` is an optional metadata cleanup for per-type
  reporting. It does not alter the primary correctness calculation.

Detailed evidence is in `adjudication.json`, `summary.json` and each batch's
`report.json` / `report.md`. The seven user-authorized citation and supporting-note corrections have now been applied; original reviewer reports are retained for history.
