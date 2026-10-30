"""Summarize saved V1/V2 runs, regressions and actual parser usage."""

import json
from pathlib import Path

ROOT = Path(__file__).parent / "results"


def jsonl(path):
    return [json.loads(s) for s in path.read_text().splitlines() if s.strip()]


def main():
    text = [
        "# V2 prompt/context/state comparison",
        "",
        "The 40 dev references are official. The 150 test references are user-created and provisional. V2 has been developed after reviewing V1 errors, so both are regression results. No answer key enters the assistant's prompts.",
        "",
        "| Version/model | Split | Score | Exact actions | Unsupported prices | Mean / p95 ms | Mean input / output tokens |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    notes, machine = [], []
    for model in ["gemma4_e2b_q4", "lfm3_1_7b_q8"]:
        versions = ["v1", "v2"] + (["v2_1"] if model.startswith("gemma") else [])
        for version in versions:
            folder = ROOT / (model if version == "v1" else version + "_" + model)
            for split in ["dev", "test"]:
                score = json.loads((folder / split / "score.json").read_text())
                details = jsonl(folder / split / "score_details.jsonl")
                traces = jsonl(folder / f"{split}_predictions_traces.jsonl")
                exact = sum(d["predicted_action"] == d["expected_action"] for d in details)
                lat, tokens = score["latency_ms"], score["tokens"]
                text.append(
                    f"| {version} {model} | {split} | {score['primary_score']:.4f} | {exact}/{len(details)} | {score['components']['hallucinated_prices_total']} | {lat['mean']:.0f} / {lat['p95']:.0f} | {tokens['mean_in']:.0f} / {tokens['mean_out']:.0f} |"
                )
                later = {
                    t["question_id"] for t in traces if t.get("state_before", {}).get("history")
                }
                later_correct = sum(
                    d["predicted_action"] == d["expected_action"]
                    for d in details
                    if d["question_id"] in later
                )
                repairs = sum(len(t.get("interpretation_attempts", [])) > 1 for t in traces)
                uncertain = sum(t.get("reason") == "interpretation_uncertain" for t in traces)
                false_refusals = sum(
                    d["predicted_action"] == "refuse" and d["expected_action"] != "refuse"
                    for d in details
                )
                machine.append(
                    {
                        "model": model,
                        "version": version,
                        "split": split,
                        "score": score["primary_score"],
                        "exact_action_matches": exact,
                        "follow_up_actions": [later_correct, len(later)],
                        "semantic_repairs": repairs,
                        "interpretation_uncertain": uncertain,
                        "unnecessary_refusals": false_refusals,
                        "latency_ms": lat,
                        "tokens": tokens,
                    }
                )
                notes += [
                    f"- {version} {model} {split}: unnecessary refusals {false_refusals}; follow-up actions {later_correct}/{len(later)}; semantic repairs {repairs}; unresolved interpretations {uncertain}."
                ]
        old = {r["question_id"]: r for r in jsonl(ROOT / model / "test/score_details.jsonl")}
        compared_version = versions[-1]
        new_folder = ROOT / (compared_version + "_" + model)
        new = {r["question_id"]: r for r in jsonl(new_folder / "test/score_details.jsonl")}
        traces = {r["question_id"]: r for r in jsonl(new_folder / "test_predictions_traces.jsonl")}
        gains, regressions = [], []
        for qid, result in new.items():
            change = result["score"] - old[qid]["score"]
            entry = {
                "question_id": qid,
                "question": traces[qid]["question"],
                "v1_score": old[qid]["score"],
                "v2_score": result["score"],
                "v2_reason": traces[qid].get("reason"),
                "compared_version": compared_version,
            }
            if change > 1e-6:
                gains.append(entry)
            if change < -1e-6:
                regressions.append(entry)
        (new_folder / "paired_changes.json").write_text(
            json.dumps({"improvements": gains, "regressions": regressions}, indent=2)
        )
        notes += [
            "",
            f"## {model} {compared_version}: paired provisional-test changes",
            "",
            f"{len(gains)} improved responses; {len(regressions)} regressed responses; {len(new) - len(gains) - len(regressions)} unchanged.",
            "",
            "Regressions:",
        ]
        notes += [
            f"- {r['question_id']}: {r['question']} ({r['v1_score']:.3f} → {r['v2_score']:.3f}; {r['v2_reason']})"
            for r in regressions
        ]
    challenge = ROOT / "v2_fresh_final"
    if (challenge / "v2/score.json").exists():
        notes += [
            "",
            "## Fresh synthetic regression challenge",
            "",
            "40 catalogue-derived questions, including four three-turn conversations. Named product lines exclude mentions in the supplied questions. This is not an official or independently human-labelled benchmark.",
        ]
        for version in ["v1", "v2", "v2_1"]:
            score = json.loads((challenge / version / "score.json").read_text())
            details = jsonl(challenge / version / "score_details.jsonl")
            exact = sum(d["predicted_action"] == d["expected_action"] for d in details)
            notes.append(
                f"- {version} Gemma: score {score['primary_score']:.4f}; exact actions {exact}/40; unsupported prices {score['components']['hallucinated_prices_total']}."
            )
    notes += [
        "",
        "Gemma V2.1 is the selected current backend. LFM was measured on the common V2.0 implementation and regressed substantially; it was not rerun after the final V2.1 fixes. The synthetic challenge informed these fixes and is therefore a regression measurement too.",
        "",
        "The bounded repair path can increase latency. Unsupported price checks and validated catalogue facts remain deterministic. A correct fact about an incorrect candidate is still a semantic failure. V1 sources are preserved in v1_source.zip; V2 source hashes and raw extractions are retained per run.",
    ]
    (ROOT / "V2_COMPARISON.md").write_text("\n".join(text + [""] + notes) + "\n")
    (ROOT / "V2_COMPARISON.json").write_text(json.dumps(machine, indent=2))
    print(ROOT / "V2_COMPARISON.md")


if __name__ == "__main__":
    main()
