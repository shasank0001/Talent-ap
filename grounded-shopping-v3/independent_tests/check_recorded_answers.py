#!/usr/bin/env python3
"""Offline checks only; never calls an endpoint. Flags require semantic review; this evaluation uses AI/subagent review.
Input JSONL: {question_id, answer, [model], [product_ids], [trace], [latency_ms]}.
Do not interpret mentioned alternatives/comparison targets as recommendations.
"""
from pathlib import Path
import argparse, collections, csv, hashlib, json, re
ROOT=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('answers',type=Path)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    if args.output.resolve().parent != ROOT:
        raise SystemExit('Output must stay in independent_tests/.')
    manifest=json.loads((ROOT/'freeze_manifest.json').read_text())
    for name,want in manifest['artifacts'].items():
        got=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
        if got!=want:raise SystemExit(f'Frozen artifact changed: {name}')
    expected={x['question_id']:x for x in map(json.loads,(ROOT/'expectations.jsonl').read_text().splitlines())}
    questions={x['question_id']:x['question_text'] for x in csv.DictReader((ROOT/'questions.csv').open())}
    records=[json.loads(line) for line in args.answers.read_text().splitlines() if line.strip()]
    model_ids=collections.defaultdict(list)
    for r in records:model_ids[r.get('model',args.answers.stem)].append(r['question_id'])
    checks=[]
    for r in records:
        qid=r['question_id'];e=expected.get(qid)
        if e is None:raise SystemExit(f'Unexpected question ID: {qid}')
        answer=r.get('answer_text',r.get('answer',r.get('response','')))
        if not isinstance(answer,str):answer=json.dumps(answer,ensure_ascii=False)
        ids=sorted(set(re.findall(r'SKU-[A-Z0-9]+',answer))|set(r.get('product_ids',r.get('cited_product_ids',[]))))
        allowed=e.get('allowed_product_ids')
        flags=[]
        if not answer.strip():flags.append('EMPTY_ANSWER')
        if allowed is not None:
            if allowed and not set(ids)&set(allowed):flags.append('NO_ELIGIBLE_ID_DETECTED_MANUAL_REVIEW')
            if set(ids)-set(allowed):flags.append('OUTSIDE_FILTER_IDS_MENTIONED_CHECK_RECOMMENDATION_VS_ALTERNATIVE')
        checks.append(dict(question_id=qid,model=r.get('model',args.answers.stem),question=questions[qid],answer=answer,observed_ids=ids,eligible_ids=allowed,flags=flags,expected_behavior=e['expected_behavior'],policy_sections=e.get('policy_sections',[]),must_not_invent=e.get('must_not_invent',[]),manual_verdict=None,manual_notes=None))
    report={'meaning':'Mechanical flags plus semantic-review worksheet (reviewed here by an AI subagent, not a human), not an automated semantic pass rate. Product title-only answers need manual matching. Clearly labelled alternatives must be reviewed in context.',
            'completeness':{m:{'records':len(ids),'missing':sorted(set(expected)-set(ids)),'duplicates':[k for k,n in collections.Counter(ids).items() if n>1]} for m,ids in model_ids.items()},
            'flag_counts':dict(collections.Counter(flag for row in checks for flag in row['flags'])),'checks':checks}
    args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'completeness':report['completeness'],'flag_counts':report['flag_counts'],'output':str(args.output)},ensure_ascii=False))
if __name__=='__main__':main()
