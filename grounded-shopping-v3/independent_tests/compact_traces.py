#!/usr/bin/env python3
"""Read-only trace compression for manual independent review."""
import json,sys
from pathlib import Path
p=Path(sys.argv[1]); wanted=set(sys.argv[2:])
answers={r['question_id']:r for r in map(json.loads,p.read_text().splitlines())}
traces={r['question_id']:r for r in map(json.loads,p.with_suffix('.traces.jsonl').read_text().splitlines())}
for qid,r in answers.items():
 if wanted and qid not in wanted:continue
 t=traces[qid]
 print('\n'+qid+' '+r['action']+' '+str(round(r['latency_ms']))+'ms')
 print('ANSWER:',r['answer_text'])
 print('UNDERSTANDING:',json.dumps(t.get('understanding'),ensure_ascii=False))
 for s in t.get('steps',[]):
  stage=s['stage']
  if stage=='tool':
   out=s.get('output',{});selected={k:v for k,v in out.items() if k in ['error','count','status','unknown_fields','resolution','result_ids','difference','requires_clarification']}
   print('TOOL',json.dumps(s.get('action'),ensure_ascii=False),'->',json.dumps(selected,ensure_ascii=False))
  elif stage in ['review','finish_error','budget_exhausted','model_error']:
   print(stage,json.dumps({k:v for k,v in s.items() if k!='stage'},ensure_ascii=False))
 print('FEEDBACK:',t.get('feedback'))
