"""Question-level comparison and conflict audit; run after the frozen experiment."""
import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parents[1]
ROOT = APP.parents[1]
PACK = ROOT / "phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant"

def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def index(path):
    return {r["question_id"]: r for r in rows(path)}

report = {}
for split, question_path in [("dev", PACK / "data/questions_dev.csv"),
                              ("test", PACK / "data/questions_test.csv"),
                              ("heldout", APP / "evaluation/heldout/questions.csv")]:
    with question_path.open() as source:
        questions = {r["question_id"]: r["question_text"] for r in csv.DictReader(source)}
    before = index(HERE / "rewrite" / split / "score_details.jsonl")
    after = index(HERE / "conflict_retry" / split / "score_details.jsonl")
    traces = index(HERE / "conflict_retry" / f"{split}_traces.jsonl")
    predictions = index(HERE / "conflict_retry" / f"{split}.jsonl")
    baseline_predictions = index(HERE / "rewrite" / f"{split}.jsonl")
    changes = []
    for qid in before:
        delta = after[qid]["score"] - before[qid]["score"]
        if abs(delta) < 1e-9:
            continue
        trace = traces[qid]
        changes.append(dict(question_id=qid, question=questions[qid], delta=delta,
                            baseline=before[qid], candidate=after[qid],
                            baseline_answer=baseline_predictions[qid],
                            candidate_answer=predictions[qid],
                            attempts=trace.get("interpretation_attempts", []),
                            reason=trace.get("reason")))
    conflicts = Counter()
    for trace in traces.values():
        for attempt in trace.get("interpretation_attempts", []):
            conflicts.update(c["slot"] for c in attempt.get("conflicts", []))
    report[split] = dict(improved=sum(c["delta"] > 0 for c in changes),
                         regressed=sum(c["delta"] < 0 for c in changes),
                         tied=len(before)-len(changes),
                         full_credit_baseline=sum(r["score"] == 1 for r in before.values()),
                         full_credit_candidate=sum(r["score"] == 1 for r in after.values()),
                         conflicts_by_slot=dict(conflicts), changes=changes)
paired_before = {(r["id"],r["lang"]): r for r in rows(HERE / "rewrite/paired/results.jsonl")}
paired_after = {(r["id"],r["lang"]): r for r in rows(HERE / "conflict_retry/paired/results.jsonl")}
report["paired_changes"] = [dict(case=key[0],language=key[1],before=paired_before[key],after=row)
                            for key,row in paired_after.items()
                            if row["pass"] != paired_before[key]["pass"]
                            or row.get("plan_ok") != paired_before[key].get("plan_ok")]
(HERE / "question_comparison.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
print(json.dumps({k:{f:v for f,v in value.items() if f != "changes"} for k,value in report.items()
                  if isinstance(value,dict)},indent=2))
