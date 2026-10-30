"""Post-run diagnostics; this is the only application-side code that reads truth."""

import argparse
import json
from collections import Counter
from pathlib import Path

from shopping.config import DEFAULT_PACK, PROJECT


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(s) for s in path.read_text().splitlines() if s.strip()]


def stage(detail: dict, trace: dict) -> str:
    if trace.get("reason") == "model_error":
        return "model/runtime"
    if "policy_selection" in trace:
        return "policy section selection/routing"
    if any("required fact not stated" in s for s in detail["issues"]):
        return "requested-field extraction/completeness"
    if trace.get("reason") in {"no_matching_product", "comparison_target_missing"}:
        return "entity/constraint extraction or resolution"
    if trace.get("reason") in {"requested_values_differ", "comparison_target_ambiguous"}:
        return "candidate set/ambiguity"
    if trace.get("reason") == "requested_field_unknown":
        return "requested-field extraction/unknown handling"
    return "intent/candidate set"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--pack", type=Path, default=DEFAULT_PACK)
    parser.add_argument(
        "--test-reference",
        type=Path,
        default=PROJECT.parent / "annotation/results/test_provisional_truth.jsonl",
    )
    parser.add_argument(
        "--out", type=Path, default=PROJECT / "FULL_CODE/results/FAILURE_ANALYSIS.md"
    )
    args = parser.parse_args()
    lines = [
        "# Local model benchmark and failure analysis",
        "",
        "Dev uses the organisers' official 40-question truth. Test uses the user's 150 provisional answers: its numbers are agreement with that reference, NOT an official hidden-test score.",
        "",
        "No answer key is passed to the assistant or its model. Inference reads only catalogue, policy and shopper questions. Application sources are frozen and hashed before these test comparisons. Dev was used for iterative development; it is not an unbiased held-out result.",
        "",
        "| Run | Split/reference | N | Score | Exact action agreement | Refusal F1 | Clarify F1 | Unsupported prices | Mean / p95 ms | Mean input / output tokens |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    if any(run.name.startswith("v2_") for run in args.runs):
        lines.insert(
            4,
            "V2 was developed after inspecting V1 failures. These dev/provisional-test results are regression measurements, not an untouched evaluation. The reference answers never enter runtime prompts.",
        )
    sections = []
    summaries = []
    all_test_answers = {
        r["question_id"]: {
            "question_id": r["question_id"],
            "question": r.get("question_text"),
            "provisional_reference": r,
            "models": {},
        }
        for r in read_jsonl(args.test_reference)
    }
    for run in args.runs:
        for split, truth_path in [
            ("dev", args.pack / "data/questions_dev_truth.jsonl"),
            ("test", args.test_reference),
        ]:
            score = json.loads((run / split / "score.json").read_text())
            details = read_jsonl(run / split / "score_details.jsonl")
            predictions = {
                r["question_id"]: r for r in read_jsonl(run / f"{split}_predictions.jsonl")
            }
            traces = {
                r["question_id"]: r for r in read_jsonl(run / f"{split}_predictions_traces.jsonl")
            }
            truth = {r["question_id"]: r for r in read_jsonl(truth_path)}
            exact = sum(d["predicted_action"] == d["expected_action"] for d in details)
            c, lat, tokens = score["components"], score["latency_ms"], score["tokens"]
            label = "official dev" if split == "dev" else "provisional test"
            lines.append(
                f"| {run.name} | {label} | {len(details)} | {score['primary_score']:.4f} | {exact}/{len(details)} | {c['refusal']['f1']:.3f} | {c['clarify']['f1']:.3f} | {c['hallucinated_prices_total']} | {lat['mean']:.0f} / {lat['p95']:.0f} | {tokens['mean_in']:.0f} / {tokens['mean_out']:.0f} |"
            )
            failures = []
            for d in details:
                if d["score"] >= 0.999999:
                    continue
                qid = d["question_id"]
                t, p, trace = truth[qid], predictions[qid], traces[qid]
                failures.append(
                    {
                        "question_id": qid,
                        "question": t.get("question_text"),
                        "stage": stage(d, trace),
                        "evaluation": d,
                        "prediction": p,
                        "reference": t,
                        "trace": trace,
                    }
                )
            (run / split / "failures.jsonl").write_text(
                "\n".join(json.dumps(f, ensure_ascii=False) for f in failures)
                + ("\n" if failures else "")
            )
            sections += [
                "",
                f"## {run.name}: {label}",
                "",
                f"{len(failures)} questions below full credit; {sum(t.get('reason') == 'model_error' for t in traces.values())} model/runtime errors.",
                "",
            ]
            counts = Counter(f["stage"] for f in failures)
            summaries.append(
                {
                    "run": run.name,
                    "split": split,
                    "reference_is_official": split == "dev",
                    "exact_action_matches": exact,
                    "n_questions": len(details),
                    "below_full_credit": len(failures),
                    "failure_stages": dict(counts),
                    "score_report": score,
                }
            )
            if split == "test":
                for qid, prediction in predictions.items():
                    all_test_answers[qid]["models"][run.name] = prediction
            sections += [f"- {name}: {count}" for name, count in counts.most_common()]
            for f in failures:
                d, p, t = f["evaluation"], f["prediction"], f["reference"]
                sections += [
                    "",
                    f"### {f['question_id']}: {f['question']}",
                    "",
                    f"- Stage: {f['stage']}",
                    f"- Expected action: `{d['expected_action']}`; predicted: `{d['predicted_action']}`; score: {d['score']:.4f}",
                    f"- Engine reason: `{f['trace'].get('reason')}`",
                    "- Scorer issues: " + "; ".join(d["issues"]),
                    "",
                    "**Assistant**",
                    "",
                    p["answer_text"],
                    "",
                    "**Reference**",
                    "",
                    t.get("reference_answer", ""),
                    "",
                    "**Effective query**",
                    "",
                    "```json",
                    json.dumps(f["trace"].get("effective_plan"), indent=2, ensure_ascii=False),
                    "```",
                ]
    lines += [
        "",
        "Local inference incurred no paid API charges. Hardware/electricity cost is not measured. Latency is per question, includes both model calls when policy is routed, and excludes model loading. Token counts are actual server-reported usage, not estimates. No response-cache replay is used in the final benchmark.",
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines + sections) + "\n")
    args.out.with_suffix(".summary.json").write_text(json.dumps(summaries, indent=2))
    combined_name = (
        "all_test_answers.jsonl"
        if args.out.name == "FAILURE_ANALYSIS.md"
        else args.out.stem + "_all_test_answers.jsonl"
    )
    args.out.with_name(combined_name).write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in all_test_answers.values()) + "\n"
    )
    print(args.out)


if __name__ == "__main__":
    main()
