#!/usr/bin/env python3
"""OFFLINE worksheet preparation/summary only. No endpoint or runtime imports."""
from pathlib import Path
import argparse,collections,csv,hashlib,json,math,statistics
HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent
V3=PRIOR.parent
CONFIGS=['gemma','lfm','hybrid']
PROTECTED=['questions.csv','expectations.jsonl','manual_scores.jsonl','manual_scores.csv','control_scores.jsonl','control_scores.csv','reference_adjudications.json','freeze_manifest.json']
WEIGHTS={'full':1.0,'partial':0.5,'fail':0.0}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
def write(name,data):
    p=HERE/name
    assert p.resolve().parent==HERE
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def guarded_inputs():
    manifest=json.loads((HERE/'review_plan.json').read_text())
    for name,h in manifest['protected_original_sha256'].items():
        if sha(PRIOR/name)!=h:raise SystemExit(f'Protected original changed: {name}; adjudicate before proceeding.')
    return manifest

def locate(config):
    directory=V3/'results'/'v31_contracts'/config
    answers=directory/'independent.jsonl'
    traces=directory/'independent.traces.jsonl'
    if not traces.exists() and (directory/'independent_traces.jsonl').exists():traces=directory/'independent_traces.jsonl'
    meta=directory/'independent.meta.json'
    return answers,traces,meta

def prepare():
    guarded_inputs()
    expected={r['question_id']:r for r in rows(PRIOR/'expectations.jsonl')}
    questions={r['question_id']:r for r in csv.DictReader((PRIOR/'questions.csv').open())}
    old={(r['model'],r['question_id']):r for r in rows(PRIOR/'manual_scores.jsonl')}
    baseline={r['question_id']:r for r in rows(PRIOR/'control_scores.jsonl')}
    adjudications=json.loads((PRIOR/'reference_adjudications.json').read_text())
    statuses={}
    for config in CONFIGS:
        ap,tp,mp=locate(config)
        aa=rows(ap) if ap.exists() else []
        tt=rows(tp) if tp.exists() else []
        count=collections.Counter(r['question_id'] for r in aa)
        trace_count=collections.Counter(r['question_id'] for r in tt)
        unexpected=sorted(set(count)-set(expected))
        if unexpected:raise SystemExit(f'{config}: unexpected question IDs {unexpected}')
        answers={r['question_id']:r for r in aa}
        traces={r['question_id']:r for r in tt}
        prior_path=HERE/f'{config}.worksheet.json'
        existing={r['question_id']:r for r in json.loads(prior_path.read_text())['cases']} if prior_path.exists() else {}
        cases=[]
        for qid,e in expected.items():
            answer=answers.get(qid);trace=traces.get(qid)
            prev=existing.get(qid,{})
            answer_hash=hashlib.sha256(json.dumps(answer,sort_keys=True).encode()).hexdigest() if answer is not None else None
            if prev.get('ai_verdict') and prev.get('answer_record_sha256')!=answer_hash:
                raise SystemExit(f'{config}/{qid}: reviewed answer changed; preserve/audit earlier verdict before updating.')
            ids=answer.get('cited_product_ids',[]) if answer else []
            eligible=e.get('allowed_product_ids');flags=[]
            if answer and eligible is not None:
                if eligible and not set(ids)&set(eligible):flags.append('NO_FROZEN_ELIGIBLE_ID_DETECTED_REVIEW_TITLES_AND_CONTEXT')
                if set(ids)-set(eligible):flags.append('OUTSIDE_FROZEN_FILTER_IDS_MENTIONED_REVIEW_ALTERNATIVES_AND_ADJUDICATIONS')
            applicable=[a for a in adjudications['adjudications'] if a.get('question_id')==qid or qid in a.get('question_ids',[])]
            cases.append({'question_id':qid,'conversation_id':questions[qid]['conversation_id'],'turn':int(questions[qid]['turn']),'question_text':questions[qid]['question_text'],
                'frozen_reference':e,'existing_adjudications':applicable,'v31_answer':answer,'answer_record_sha256':answer_hash,'v31_trace_path':str(tp),'v31_trace_line':next((i for i,r in enumerate(tt,1) if r['question_id']==qid),None),
                'trace_summary':{'error':trace.get('error'),'understanding':trace.get('understanding'),'feedback':trace.get('feedback'),'steps':[{k:s[k] for k in ['stage','action','output','error'] if k in s} for s in trace.get('steps',[]) if s.get('stage') in ['tool','review','finish_error','budget_exhausted','model_error']], 'call_errors':[{'stage':c.get('stage'),'attempt':c.get('attempt'),'error':c['error']} for c in trace.get('calls',[]) if 'error' in c]} if trace else None,
                'raw_reference_flags':flags,'prior_v30_same_config':old[(config,qid)],'prior_v21_gemma_control':baseline[qid],
                'ai_verdict':prev.get('ai_verdict'),'cause':prev.get('cause'),'notes':prev.get('notes'),'source_evidence':prev.get('source_evidence')})
        complete=len(aa)==28 and len(tt)==28 and set(count)==set(expected) and all(n==1 for n in count.values()) and all(trace_count[q]==1 for q in expected) and mp.exists()
        status={'answers':len(aa),'traces':len(tt),'missing_ids':sorted(set(expected)-set(count)),'duplicates':{q:n for q,n in count.items() if n>1},'metadata_exists':mp.exists(),'inference_complete':complete,'ai_verdicts_entered':sum(c['ai_verdict'] in WEIGHTS for c in cases)}
        statuses[config]=status
        write(f'{config}.worksheet.json',{'review_provenance':'AI/subagent semantic review; not human judgment. Mechanical flags are not verdicts.','status':status,'cases':cases})
    write('preparation_status.json',statuses)
    print(json.dumps(statuses,indent=2))

def summarize():
    guarded_inputs();all_scores=[];summaries={}
    for config in CONFIGS:
        worksheet=json.loads((HERE/f'{config}.worksheet.json').read_text())
        if not worksheet['status']['inference_complete']:raise SystemExit(f'{config}: inference incomplete; run prepare after metadata arrives.')
        ap,tp,mp=locate(config);current={r['question_id']:r for r in rows(ap)}
        meta=json.loads(mp.read_text())
        if meta.get('source_changed') or meta.get('source_changed_during_run'):raise SystemExit(f'{config}: source changed during run')
        if meta.get('questions_sha256') and meta['questions_sha256']!=sha(PRIOR/'questions.csv'):raise SystemExit(f'{config}: question hash mismatch')
        scores=[]
        for c in worksheet['cases']:
            if c['ai_verdict'] not in WEIGHTS or not c['notes'] or not c['source_evidence']:raise SystemExit(f'{config}/{c["question_id"]}: complete AI semantic review required')
            if hashlib.sha256(json.dumps(current[c['question_id']],sort_keys=True).encode()).hexdigest()!=c['answer_record_sha256']:raise SystemExit('Reviewed answer changed')
            v=c['ai_verdict'];a=c['v31_answer'];p=c['prior_v30_same_config']['verdict'];b=c['prior_v21_gemma_control']['verdict']
            scores.append({'model':config,'version':'v3.1','question_id':c['question_id'],'verdict':v,'cause':c['cause'],'notes':c['notes'],'source_evidence':c['source_evidence'],'reviewer':'AI/subagent','v30_same_config_verdict':p,'v21_gemma_control_verdict':b,'delta_vs_v30':WEIGHTS[v]-WEIGHTS[p],'delta_vs_v21_gemma_control':WEIGHTS[v]-WEIGHTS[b]})
        (HERE/f'{config}.scores.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in scores))
        lat=[r['latency_ms'] for r in rows(ap)];counts=dict(collections.Counter(r['verdict'] for r in scores))
        pair=lambda field:{label:[r['question_id'] for r in scores if (r[field]>0 if label=='v31_win' else r[field]<0 if label=='prior_win' else r[field]==0)] for label in ['v31_win','prior_win','tie']}
        summaries[config]={'n':28,'verdicts':counts,'full_completion_percent':round(100*counts.get('full',0)/28,2),'weighted_completion_percent':round(100*sum(WEIGHTS[r['verdict']] for r in scores)/28,2),'paired_vs_v30_same_config':pair('delta_vs_v30'),'paired_vs_v21_gemma_control':pair('delta_vs_v21_gemma_control'),'median_ms':round(statistics.median(lat),1),'p95_ms':round(sorted(lat)[math.ceil(.95*len(lat))-1],1),'input_hashes':{str(p):sha(p) for p in [ap,tp,mp]},'meta':meta}
        all_scores.extend(scores)
    (HERE/'v31_scores.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in all_scores))
    with (HERE/'v31_scores.csv').open('w',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=list(all_scores[0]));writer.writeheader();writer.writerows(all_scores)
    write('v31_summary.json',{'review_provenance':'AI/subagent semantic review, not human judgment or human validation. Same original rubric/adjudications.','comparison_limits':['Original28-question challenge AI rubric differs from supplied official scoring.','V2.1 control uses Gemma only; comparisons against LFM/hybrid are additionally model-confounded.','Sampling, token budgets, orchestration and state trajectories must be reported from metadata; same questions alone do not isolate causes.'],'configs':summaries})
    print(json.dumps({k:{f:v for f,v in d.items() if f in ['verdicts','full_completion_percent','weighted_completion_percent']} for k,d in summaries.items()},indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('operation',choices=['prepare','summarize']);args=parser.parse_args()
    prepare() if args.operation=='prepare' else summarize()
