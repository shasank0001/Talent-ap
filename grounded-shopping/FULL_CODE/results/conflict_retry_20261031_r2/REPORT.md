# Conflict/retry experiment — 31 October 2026

Recommendation: retain V2.3. The candidate regresses on all four requested sets. It remains opt-in; no submission or default behavior was promoted.

## Matched live results

Gemma 4 E4B Q4_0, llama.cpp a7af149, four slots with 8192 context each, temperature 0, seed 42, 700 output tokens, no application replay cache. Both modes used the same server and inputs. Existing sets are regression/selection evidence; the test key is provisional. These are weighted evaluator scores, not accuracy percentages.

| Set | V2.3 | Conflict/retry | Improved / regressed / tied questions |
|---|---:|---:|---:|
| dev (40) | 1.000000 | 0.850000 | 0 / 6 / 34 |
| test (150) | 0.908300 | 0.835967 | 2 / 13 / 135 |
| heldout (136) | 0.961912 | 0.869265 | 0 / 13 / 123 |

| Paired-language check | V2.3 | Conflict/retry |
|---|---:|---:|
| Composite | 51/111 | 48/111 |
| Search plan | 58/102 | 54/102 |
| Route | 97/111 | 83/111 |
| Language selector | 70/111 | 70/111 |

All 326 scored predictions per mode and all 111 paired variants per mode completed. No missing predictions or scorer-detected hallucinated prices on the three scored sets. Application sources and frozen inputs remained unchanged during the final run.

## Why it regressed

The candidate computes V2.3 normalization on a copy, reports meaning-bearing differences as typed conflicts, and sends them through the existing single semantic retry. It never adopts the canonicalizer’s proposed rewrite. Repeated disagreements use the existing clarification path, preserving the active search. Evidence text, collection order and equivalent spacing in catalogue identity names do not count as semantic differences. Existing validation, routing, and state logic remain in place; this experiment does not remove all deterministic edits from the application.

The existing phrase checker is too broad to make every disagreement blocking. It can add a requested field merely because a descriptor occurs in the question. For example, the fountain-pen stock question repeatedly conflicts because the checker additionally requests pen_type. The model keeps its stock-only interpretation and the app clarifies instead of answering. Other failures involve feature questions, comparison targets and unsupported-product flags.

| Set | Candidate semantic retries | Candidate unresolved | V2.3 unresolved |
|---|---:|---:|---:|
| dev | 11 | 6 | 0 |
| test | 20 | 13 | 0 |
| heldout | 19 | 15 | 1 |

The two observed test improvements occur in the unchanged policy path and are not direct evidence of conflict-retry benefit. Candidate test also had two final model-output errors; the baseline had none. Raw calls, retries and question-level differences are retained. These results reject this strict candidate, not the broader idea of returning well-founded semantic conflicts to the model.

## Batching

Independent conversations run concurrently, with turns kept in numeric order within each conversation. Each worker owns its model client, call log and assistant state. The paired runner also isolates its mutable capture wrapper per worker. Output ordering is deterministic.

Serial V2.3 dev took 154.61 seconds; four-way batching took 67.39 seconds: **2.29× throughput**. All 40 serial/batched dev outputs matched on actions, cited products, policy sections, prices and facts. This is a dev-workload measurement, not a universal speed claim. Candidate dev took 87.96 seconds due to retries.

## Validation and use

129 Python tests passed; targeted Ruff checks passed. The source archive, tests archive, implementation diff, source/input hashes, model/binary hashes, metadata and raw traces are in this directory. The first run in ../conflict_retry_20261031 was stopped after an identity-spacing comparison bug was found; its incomplete evidence is preserved and is not used for the final result.

Default: `R3_NORMALIZATION_MODE=rewrite` (V2.3). Enable the inactive candidate with `R3_NORMALIZATION_MODE=conflict_retry`. Batched CLI: `python run.py ... --workers 4`; paired CLI also supports `--workers 4`. Start the server with the command settings in server_manifest.json, then reproduce the full comparison with `python evaluation/run_conflict_experiment.py --out /absolute/path/to/a/new/results/directory`.

See summary.json for aggregate metrics, question_comparison.json for before/after answers and conflicts, batch_correctness.json for serial equivalence, and validation.json for checks.
