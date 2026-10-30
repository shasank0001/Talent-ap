#!/usr/bin/env python3
"""Offline independent metrics. No network calls or runtime imports."""
from pathlib import Path
import collections,hashlib,json,statistics,math
ROOT=Path(__file__).resolve().parent
DATA=Path('/home/shasank/shasank/Hackathons/talent ap/phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant/data')
products={p['product_id']:p for p in map(json.loads,(DATA/'catalogue.jsonl').read_text().splitlines())}
manifest=json.loads((ROOT/'freeze_manifest.json').read_text())
for name,want in manifest['artifacts'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==want
scores=[json.loads(x) for x in (ROOT/'manual_scores.jsonl').read_text().splitlines()]
summary={'rubric':{'full':1,'partial':0.5,'fail':0,'meaning':'AI/subagent assessment of shopper task completion, not human judgments or mechanical flag counts. Strict availability preference adjudicated separately. Generic clarification gets partial only when an actual ambiguity exists (IT07).'},'configs':{},'frozen_artifacts_unchanged':True,'review_provenance':{'reviewer':'independent AI subagent','method':'manual semantic inspection of recorded answers and traces','human_judgments':False,'human_validated':False,'reference_adjudication_scope':'IT19 triply-stainless adjudication is applied to manual verdicts; frozen expectations and raw mechanical flags remain unchanged.'}}
for model in ['gemma','lfm','hybrid']:
 path=ROOT/'results'/f'{model}.jsonl'
 if not path.exists():continue
 answers=[json.loads(l) for l in path.read_text().splitlines()];traces=[json.loads(l) for l in path.with_suffix('.traces.jsonl').read_text().splitlines()]
 meta=json.loads(path.with_suffix('.meta.json').read_text()) if path.with_suffix('.meta.json').exists() else None
 ss=[s for s in scores if s['model']==model]
 latency=[a['latency_ms'] for a in answers]
 checks=collections.Counter();errs=[]
 for a in answers:
  for p in a['stated_prices']:
   checks['price_claims']+=1
   if products.get(p['product_id'],{}).get('price_inr')!=p['price_inr']:errs.append({'question_id':a['question_id'],'claim':p})
  for f in a['stated_facts']:
   checks['fact_claims']+=1;p=products.get(f['product_id'],{});k=f['field'];v=p.get(k,p.get('attributes',{}).get(k))
   if k=='discount_inr':v=p.get('mrp_inr',0)-p.get('price_inr',0)
   if v!=f['value']:errs.append({'question_id':a['question_id'],'claim':f})
  checks['unknown_cited_ids']+=sum(p not in products for p in a['cited_product_ids'])
 calls=[c for t in traces for c in t.get('calls',[])]
 errors=[{'question_id':t['question_id'],'model':c['model'],'stage':c['stage'],'error':c['error']} for t in traces for c in t.get('calls',[]) if 'error' in c]
 toolerrors=[{'question_id':t['question_id'],'action':s['action'],'error':s['output']['error']} for t in traces for s in t.get('steps',[]) if s['stage']=='tool' and 'error' in s.get('output',{})]
 oddreviews=[t['question_id'] for t in traces for s in t.get('steps',[]) if s['stage']=='review' and s['output']['complete'] and s['output'].get('issues')]
 counts=dict(collections.Counter(s['verdict'] for s in ss))
 summary['configs'][model]={'n_answers':len(answers),'unique_question_ids':len({a['question_id'] for a in answers}),'actions':dict(collections.Counter(a['action'] for a in answers)),'manual_verdicts':counts,'full_completion_percent':round(100*counts.get('full',0)/28,2),'weighted_completion_percent':round(100*sum({'full':1,'partial':.5,'fail':0}[s['verdict']] for s in ss)/28,2),'manual_scores_complete':len(ss)==28,'median_ms':round(statistics.median(latency),1),'p95_ms':round(sorted(latency)[math.ceil(.95*len(latency))-1],1),'mean_ms':round(statistics.mean(latency),1),'total_tokens_in':sum(a['tokens_in'] for a in answers),'total_tokens_out':sum(a['tokens_out'] for a in answers),'calls':len(calls),'model_call_errors':errors,'top_level_trace_errors':[{'question_id':t['question_id'],'error':t['error']} for t in traces if 'error' in t],'tool_error_count':len(toolerrors),'turns_with_tool_errors':len({x['question_id'] for x in toolerrors}),'finish_error_count':sum(s['stage']=='finish_error' for t in traces for s in t.get('steps',[])),'budget_exhausted_turns':sum(any(s['stage']=='budget_exhausted' for s in t.get('steps',[])) for t in traces),'complete_true_with_issues':oddreviews,'fact_integrity':{**dict(checks),'errors':errs},'meta':meta}
(ROOT/'evaluation_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({m:{k:v for k,v in s.items() if k in ['n_answers','actions','manual_verdicts','model_call_errors','median_ms','p95_ms','tool_error_count','budget_exhausted_turns','fact_integrity']} for m,s in summary['configs'].items()},indent=2))
