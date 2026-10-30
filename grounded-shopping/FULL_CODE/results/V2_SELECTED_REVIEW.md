# Selected V2.1 review

Gemma 4 E2B Q4_0 is the selected backend. Official dev: score 1.0000, 40/40 exact actions. User-created provisional 150-reference set: score 0.9110, 141/150 exact actions, zero unsupported prices. Mean/p95 response time is 1.94/2.76 seconds, compared with V1's 1.60/2.01 seconds. Average input tokens decreased from 2292 to 1633; output tokens increased from 178 to 190. There were no model/runtime errors.

The dev and provisional references informed development. The additional synthetic challenge also informed the final fixes: V1 scored 35/40 exact actions, initial V2.0 scored 34/40, and selected V2.1 scored 40/40. These are regression results, not independent estimates of hidden-test accuracy. No reference key enters runtime inference.

## What changed

The system prompt defines current-turn edits, explicit state operations, requested facts versus filters, unknown requirements, identity evidence and bounded repair. Catalogue-derived context supplies relevant field definitions, types, canonical values, aliases and identity candidates. Dynamic schemas constrain names and categories. Code validates extracted edits and owns their merge into conversation state. Pending clarification candidates restrict variant replies. Ranking, filtering, fact copying and price checks remain deterministic. Policy requests receive the complete policy for subsection selection; output quotes source text.

All 49 unit tests pass, as do Ruff lint and formatting. Dev, test and the selected synthetic run have identical frozen runtime hashes and no response-cache replay. `v2_1_validation.json` records artifact verification. `v2_1_source.zip` preserves application/test sources. The selected 150 predictions and their source metadata are in `../../submission/`.

## What still fails

There are 25 responses below full credit, including nine action disagreements. Six responses regressed against V1 while 28 improved; the rest were unchanged. Every below-full-credit response is retained in `V2_SELECTED_FAILURE_ANALYSIS.md` and the run's `test/failures.jsonl`.

1. **Omitted requirements remain the largest semantic gap.** Examples include SPF 50, hard shell, willow type, wireless, jar count, cabin size and teddy bear. Returned facts may be real while candidates violate the shopper's requirements. Evidence validation rejects invented edits but does not guarantee that the model extracted every required edit. The next general improvement should check coverage of recognized category values and explicit quantities before search, with clarification or a targeted repair for uncovered phrases.
2. **Numeric meaning and follow-up intent can still be wrong.** A backpack that must fit a 17-inch laptop was filtered using `lt 17` instead of `gte 17`; a later price lookup retained browsing intent. These require field-aware comparison semantics and an explicit intent transition, rather than more confidence in copied prices.
3. **Four policy responses select the wrong support.** Price matching, out-of-stock preorders and Dubai shipping were incorrectly marked unsupported; sale-item returns cited generic return rules. The complete policy was available, so missing retrieval was not the cause. A small structured policy topic index and section coverage validation are better next candidates than embeddings for this policy.
4. **Identity and comparison extraction still need work.** A Hindi price phrase became a fake brand in the neem face-wash question. A comparison dropped blue constraints and asked an unnecessary clarification. Two other interpretations exhausted their repair allowance and asked the user to rephrase. Those honest clarifications still count as failures where an answer was possible.
5. **Some partial penalties reflect answer completeness or reference preferences.** The discount answer supplied the correct discount but omitted the selling price requested by the provisional reference. Extra correctly copied variants also lose precision. These should be reviewed individually rather than treating all partial scores as equivalent defects or changing reference labels to improve scores.

The current guard guarantees are narrower than full semantic correctness. Zero unsupported prices means the quoted prices match cited catalogue records; it does not prove that those records satisfy the whole question.

## Model decision

LFM3 1.7B Q8_0 was measured on the common V2.0 implementation: dev 0.3550 and provisional test 0.3865, below its V1 results of 0.7175 and 0.5431. It frequently failed the richer extraction contract, producing 78 unresolved interpretations on the 150 questions despite bounded repair. It remains experimental and was not rerun on V2.1. The evidence supports Gemma for this pipeline, not a claim about either model's general capability.

The next evaluation should use newly written, independently reviewed questions that have not informed these changes, especially numeric requirements, compound comparisons and policy paraphrases.
