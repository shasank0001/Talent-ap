"""Independent post-run source-fact audit and compact trace diagnostics."""

import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

from run import PACK, ROOT, fingerprints


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default="v31_contracts")
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    folder = ROOT / "results" / args.run_id
    catalogue = {r["product_id"]: r for r in rows(PACK / "data/catalogue.jsonl")}
    policy = (PACK / "data/policy.md").read_text()
    sections = {
        m[1]: m[2].strip()
        for m in re.finditer(r"^### (\d+\.\d+) [^\n]+\n(.*?)(?=^## |^### |\Z)", policy, re.M | re.S)
    }
    manifest = json.loads((folder / "freeze.json").read_text())
    results = []
    mismatches = []
    for path in sorted(folder.rglob("*.jsonl")):
        if path.stem not in {"dev", "test", "independent", "heldout"}:
            continue
        if not path.with_suffix(".meta.json").exists():
            continue
        predictions = rows(path)
        traces = rows(path.with_suffix(".traces.jsonl"))
        meta = json.loads(path.with_suffix(".meta.json").read_text())
        errors = collections.Counter()
        stages = collections.Counter()
        terminal = collections.Counter()
        budgets = collections.Counter()
        prices = facts = 0
        for prediction in predictions:
            qid = prediction["question_id"]
            if any(pid not in catalogue for pid in prediction["cited_product_ids"]):
                mismatches.append(
                    {"file": str(path), "question_id": qid, "kind": "unknown_citation"}
                )
            for item in prediction["stated_prices"]:
                prices += 1
                row = catalogue.get(item["product_id"])
                if (
                    not row
                    or item["product_id"] not in prediction["cited_product_ids"]
                    or row["price_inr"] != item["price_inr"]
                ):
                    mismatches.append(
                        {"file": str(path), "question_id": qid, "kind": "price", "item": item}
                    )
            for item in prediction["stated_facts"]:
                facts += 1
                row = catalogue.get(item["product_id"])
                expected = None
                if row:
                    if item["field"] == "discount_inr":
                        expected = row["mrp_inr"] - row["price_inr"]
                    else:
                        expected = row.get(item["field"], row["attributes"].get(item["field"]))
                if (
                    not row
                    or item["product_id"] not in prediction["cited_product_ids"]
                    or expected != item["value"]
                    or (isinstance(expected, bool) != isinstance(item["value"], bool))
                ):
                    mismatches.append(
                        {"file": str(path), "question_id": qid, "kind": "fact", "item": item}
                    )
            for pid in prediction["cited_policy_sections"]:
                if pid not in sections or sections[pid] not in prediction["answer_text"]:
                    mismatches.append(
                        {
                            "file": str(path),
                            "question_id": qid,
                            "kind": "policy_quote",
                            "section": pid,
                        }
                    )
        for trace in traces:
            for step in trace.get("steps", []):
                stages[step["stage"]] += 1
                if step["stage"] == "budget_exhausted":
                    budgets[step.get("reason", "unspecified_in_v3")] += 1
                if step["stage"] == "review":
                    terminal[step["output"].get("outcome", "unspecified_in_v3")] += 1
                if step["stage"] in {"finish_error", "state_edit_error"}:
                    errors[step.get("error", "unknown")] += 1
                if step["stage"] == "tool" and step.get("output", {}).get("error"):
                    errors[step["output"]["error"]] += 1
        latency = sorted(p["latency_ms"] for p in predictions)
        result = {
            "file": str(path.relative_to(folder)),
            "n": len(predictions),
            "price_claims": prices,
            "fact_claims": facts,
            "actions": dict(collections.Counter(p["action"] for p in predictions)),
            "mean_ms": sum(latency) / len(latency),
            "p95_ms": latency[max(0, int(len(latency) * 0.95 + 0.999) - 1)],
            "mean_tokens_in": sum(p["tokens_in"] for p in predictions) / len(predictions),
            "mean_tokens_out": sum(p["tokens_out"] for p in predictions) / len(predictions),
            "stages": dict(stages),
            "review_outcomes": dict(terminal),
            "budget_reasons": dict(budgets),
            "top_errors": errors.most_common(12),
            "turn_errors": sum("error" in t for t in traces),
            "call_errors": sum("error" in c for t in traces for c in t["calls"]),
            "state_commits": sum(t.get("state_committed", False) for t in traces),
            "source_changed": meta["source_changed"],
            "question_ids_unique": len({p["question_id"] for p in predictions}) == len(predictions),
            "prediction_trace_ids_match": {p["question_id"] for p in predictions}
            == {t["question_id"] for t in traces},
        }
        score = path.parent / path.stem / "score.json"
        if score.exists():
            result["score"] = json.loads(score.read_text())["primary_score"]
        results.append(result)
    candidate = [r for r in results if not r["file"].startswith("baseline_v3/")]
    old = [r for r in results if r["file"].startswith("baseline_v3/")]
    summary = {
        "runtime_and_data_match_freeze": manifest["runtime_and_data"]
        == fingerprints(PACK / "data"),
        "evaluation_files_match_freeze": all(
            hashlib.sha256(Path(p).read_bytes()).hexdigest() == sha
            for p, sha in manifest["evaluation_files"].items()
        ),
        "candidate_turns": sum(r["n"] for r in candidate),
        "v3_baseline_turns": sum(r["n"] for r in old),
        "price_claims": sum(r["price_claims"] for r in results),
        "fact_claims": sum(r["fact_claims"] for r in results),
        "mismatches": mismatches,
        "runs": results,
    }
    (
        folder / ("SOURCE_AUDIT.partial.json" if args.allow_partial else "SOURCE_AUDIT.json")
    ).write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(
        json.dumps({k: v for k, v in summary.items() if k != "runs"}, ensure_ascii=False, indent=2)
    )
    if not args.allow_partial:
        assert summary["candidate_turns"] == 790 and summary["v3_baseline_turns"] == 72
    assert summary["runtime_and_data_match_freeze"] and summary["evaluation_files_match_freeze"]
    assert not mismatches and all(
        not r["source_changed"] and r["question_ids_unique"] and r["prediction_trace_ids_match"]
        for r in results
    )


if __name__ == "__main__":
    main()
