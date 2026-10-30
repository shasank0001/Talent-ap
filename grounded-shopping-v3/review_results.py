"""Post-inference metrics and failure evidence; never imported by inference."""

import argparse
import collections
import json

from run import ROOT


def jl(p):
    return [json.loads(s) for s in p.read_text().splitlines() if s.strip()]


def diagnose(folder, split):
    score = json.loads((folder / split / "score.json").read_text())
    details = jl(folder / split / "score_details.jsonl")
    preds = {r["question_id"]: r for r in jl(folder / f"{split}.jsonl")}
    traces = {r["question_id"]: r for r in jl(folder / f"{split}.traces.jsonl")}
    counts = collections.Counter()
    failures = []
    for d in details:
        if d["score"] >= 0.999999:
            continue
        t = traces[d["question_id"]]
        steps = t.get("steps", [])
        if t.get("error"):
            stage = "model/API/schema error"
            if "context" in t["error"].lower() or "exceed" in t["error"].lower():
                stage = "context budget error"
        elif any(s["stage"] == "budget_exhausted" for s in steps):
            stage = "agent budget exhausted"
        elif any(s["stage"] == "review" and not s["output"]["complete"] for s in steps):
            stage = "completion review/correction"
        elif preds[d["question_id"]]["cited_policy_sections"]:
            stage = "policy support or relevance"
        else:
            stage = "understanding/tool selection/candidate coverage"
        counts[stage] += 1
        failures.append(
            {
                "question_id": d["question_id"],
                "question": t["question"],
                "primary_stage": stage,
                "evaluation": d,
                "prediction": preds[d["question_id"]],
                "understanding": t.get("understanding"),
                "feedback": t.get("feedback", []),
                "error": t.get("error"),
                "steps": steps,
            }
        )
    (folder / split / "failures.jsonl").write_text(
        "".join(json.dumps(f, ensure_ascii=False) + "\n" for f in failures)
    )
    calls = [c for t in traces.values() for c in t["calls"]]
    summary = {
        "config": folder.name,
        "split": split,
        "n": len(preds),
        "score": score["primary_score"],
        "exact_actions": sum(d["predicted_action"] == d["expected_action"] for d in details),
        "full_credit": len(preds) - len(failures),
        "unsupported_prices": score["components"]["hallucinated_prices_total"],
        "latency_ms": score["latency_ms"],
        "tokens": score["tokens"],
        "calls_per_question": len(calls) / len(preds),
        "calls_by_stage": dict(collections.Counter(c["stage"] for c in calls)),
        "call_errors": sum("error" in c for c in calls),
        "turn_errors": sum("error" in t for t in traces.values()),
        "budget_exhausted": sum(
            any(s["stage"] == "budget_exhausted" for s in t.get("steps", []))
            for t in traces.values()
        ),
        "completion_reviews_rejected": sum(
            s["stage"] == "review" and not s["output"]["complete"]
            for t in traces.values()
            for s in t.get("steps", [])
        ),
        "failure_stages": dict(counts),
    }
    return summary, failures


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run-id", default="v31_contracts")
    a = p.parse_args()
    run = ROOT / "results" / a.run_id
    lines = [
        "# V3.1 measured results and failure review",
        "",
        "V2.1 remains preserved. These are results for the frozen V3.1 tool-agent implementation; Gemma, LFM Q8 and the Gemma-understanding/LFM-agent hybrid share tools and execution limits. Dev and the 150 provisional-reference questions informed earlier development and are regression measurements. The 150 reference is not official hidden truth. No reference key enters runtime inference.",
        "",
        "| Config | Split | Score | Exact actions | Full credit | Unsupported prices | Mean / p95 seconds | Calls/question | Mean input/output tokens |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    summaries = []
    sections = []
    for config in ["gemma", "lfm", "hybrid", "hybrid_gemma_review"]:
        for split in ["dev", "test"]:
            folder = run / config
            if not (folder / split / "score.json").exists():
                continue
            summary, failures = diagnose(folder, split)
            summaries.append(summary)
            s = summary
            lat = s["latency_ms"]
            tok = s["tokens"]
            lines.append(
                f"| {config} | {split} | {s['score']:.4f} | {s['exact_actions']}/{s['n']} | {s['full_credit']}/{s['n']} | {s['unsupported_prices']} | {lat['mean'] / 1000:.2f} / {lat['p95'] / 1000:.2f} | {s['calls_per_question']:.2f} | {tok['mean_in']:.0f} / {tok['mean_out']:.0f} |"
            )
            sections += [
                "",
                f"## {config}: {split}",
                "",
                "Primary failure grouping: " + json.dumps(s["failure_stages"]) + ".",
                f"Turn errors: {s['turn_errors']}; errored model-call attempts: {s['call_errors']}; exhausted agent budgets: {s['budget_exhausted']}; rejected completion reviews: {s['completion_reviews_rejected']}.",
                "",
            ]
            for f in sorted(failures, key=lambda f: f["evaluation"]["score"])[:12]:
                sections += [
                    f"### {f['question_id']}: {f['question']}",
                    "",
                    f"Score {f['evaluation']['score']:.4f}; expected {f['evaluation']['expected_action']}, predicted {f['prediction']['action']}; stage {f['primary_stage']}.",
                    "",
                    "Observed answer: " + f["prediction"]["answer_text"],
                    "",
                ]
                if f["error"]:
                    sections += ["Error: " + f["error"], ""]
                if f["feedback"]:
                    sections += ["Feedback: " + json.dumps(f["feedback"], ensure_ascii=False), ""]
    # Never overwrite the frozen V3.0 reports when reviewing a new run.
    (run / "METRICS.json").write_text(json.dumps(summaries, indent=2) + "\n")
    (run / "MEASURED_FAILURES.md").write_text("\n".join(lines + sections) + "\n")
    print(
        json.dumps(
            [
                {
                    k: s[k]
                    for k in [
                        "config",
                        "split",
                        "score",
                        "exact_actions",
                        "full_credit",
                        "turn_errors",
                        "budget_exhausted",
                    ]
                }
                for s in summaries
            ],
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
