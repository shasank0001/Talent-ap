"""Inspect one saved inference trace. Reads logs only; makes no model calls."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def compact(trace):
    events = []
    for step in trace.get("steps", []):
        stage = step["stage"]
        if stage == "tool":
            result = step["output"]
            view = {
                k: result[k]
                for k in ["id", "kind", "status", "count", "error", "unknown_fields", "resolution"]
                if k in result
            }
            if "examples" in result:
                view["displayed_product_ids"] = [r["product_id"] for r in result["examples"]]
            events.append({"stage": stage, "action": step["action"], "result_summary": view})
        elif stage in {
            "review",
            "finish_error",
            "budget_exhausted",
            "completion_candidate",
            "proposed_finish",
        }:
            events.append(step)
    return {
        "question_id": trace.get("question_id"),
        "question": trace.get("question"),
        "understanding": trace.get("understanding"),
        "state_before": trace.get("state_before"),
        "events": events,
        "feedback": trace.get("feedback", []),
        "error": trace.get("error"),
        "calls": [
            {
                k: c[k]
                for k in [
                    "model",
                    "stage",
                    "attempt",
                    "finish_reason",
                    "tokens_in",
                    "tokens_out",
                    "latency_ms",
                    "error",
                ]
                if k in c
            }
            for c in trace.get("calls", [])
        ],
        "state_after": trace.get("state_after"),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", choices=["gemma", "lfm", "hybrid"], default="gemma")
    p.add_argument("--split", choices=["dev", "test"], default="test")
    p.add_argument(
        "--file",
        type=Path,
        help="Override default V3 trace file, e.g. independent_tests/results/hybrid.traces.jsonl",
    )
    p.add_argument("--question", required=True, help="Question ID, e.g. IT16 or Q-Y9NLBBEV")
    p.add_argument(
        "--raw", action="store_true", help="Include all recorded fields and raw model responses"
    )
    a = p.parse_args()
    path = a.file or ROOT / f"results/v3_initial/{a.config}/{a.split}.traces.jsonl"
    with path.open() as f:
        for line_number, line in enumerate(f, 1):
            trace = json.loads(line)
            if trace.get("question_id") == a.question:
                print(
                    json.dumps(
                        {
                            "file": str(path.resolve()),
                            "line": line_number,
                            "trace": trace if a.raw else compact(trace),
                        },
                        indent=2,
                        ensure_ascii=False,
                    )
                )
                return
    p.exit(1, f"Question {a.question!r} not found in {path}\n")


if __name__ == "__main__":
    main()
