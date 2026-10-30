#!/usr/bin/env python3
"""Offline V2.1 control scoring provenance and summary. Never calls inference."""
import collections,csv,hashlib,json,math,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parent
INPUT=ROOT.parent/'results'/'v2_1_independent_control'
DATA=ROOT.parent.parent/'phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0'/'R3_Grounded_Shopping_Assistant'/'data'
protected=['questions.csv','expectations.jsonl','manual_scores.jsonl','manual_scores.csv']
old_hashes={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in protected}
assert old_hashes['manual_scores.jsonl']=='acd4967eb2679b7928a65e521a0f8eab12a757433a1386334dd369ffd4a5f696'
notes={
1:('fail','interpretation_validation','Material negation incorrectly expanded to a single allowed material. Trace rejects glass/stainless steel as unsupported by plastic ki na ho, and rejects the correct auto-shutoff meaning of automatic band ho. Two attempts, no answer.'),
2:('fail','mixed_route+policy_selection','Delivery keyword bypasses product parser and routes the whole mixed warranty/product+shipping request to policy. Selector cites3.1/2.1 but marks unsupported=true; final falsely claims policy does not specify it. No product or delivery answer.'),
3:('fail','numeric_evidence_validation','Extracted power-bank filters are correct:>=20000mAh,>=18W,<=1500. Both attempts are rejected because numeric20000 is deemed unsupported by quoted20,000 mAh or more. No recommendation.'),
4:('fail','context+interpretation_validation','No valid prior power-bank plan; follow-up first rejected for prior budget evidence, then misparsed as Chargers with price>=22.5 and discount>0. Generic clarification.'),
5:('fail','interpretation+normalization','Omits17-inch laptop/orderability; normalization converts25-35L range to exact35L. Returns five false matches including OOS instead of verified no-match.'),
6:('fail','state+normalization','Correction becomes new_search, prior water-resistance/budget constraints discarded, laptop fit uses eq15.6, then supported backpack is marked unsupported for lack of new anchor. False no-match.'),
7:('partial','comparison_interpretation','Generic uncertainty/rephrase response receives same partial credit as V3IT07 because actual colour ambiguity exists. Trace itself shows invalid combined line, invented700L capacity and malformed comparison targets, not successful ambiguity resolution.'),
8:('fail','comparison_identity','Comparison targets keep ZenFit/VegaPlus as brands even after top-level line/brand repair; unresolved_brand yields false missing-target refusal. No capacity/price comparison.'),
9:('fail','context+interpretation_validation','Prior brand evidence rejected; green tea misread as colourgreen and temperature control mapped to auto_shutoff. No resolved product or explicit unlisted-temperature answer.'),
10:('fail','normalization','Extracted SPF>=50 and sensitive skin are correct, but normalized/effective plan drops SPF and keeps sensitive+<=500. Final list includes three SPF30 products as matches.'),
11:('fail','policy_intent+state','Opened-seal/wrong-item question treated as new sunscreen product search. Prior filters discarded and type flagged unsupported; final product no-match does not answer return exceptions.'),
12:('partial','availability_preference','Core feature/battery/budget filters correct. Includes four orderable matches plus OOS SKU-AU47O5WQ; output shows battery only and does not disclose stock. Partial for secondary orderability limitation, not a fabricated stock claim. Same coarse grade as V3, whose OOS label is more transparent.'),
13:('fail','policy_intent+state','Defective-earbud/seal exception question becomes unfiltered78-earbud list after prior filters are removed. No return/replacement/refund policy answer.'),
14:('full','none','Correctly states no matching socks in catalogue. Trace marks product unsupported; fixed catalogue has no socks. Same no-match outcome rubric used for V3.'),
15:('fail','interpretation+normalization','Material negation becomes material<PVC and minimum thickness becomes exact8mm in normalized plan. Produces false no-match despite15 available eligible mats.'),
16:('fail','negation+state_validation','Pink/blue exclusions misread as inclusions, and actor tries removing prior material/thickness/budget. Removal guard rejects both attempts. No eligible recommendation.'),
17:('fail','negation','Not sleeveless becomes sleeve=sleeveless, despite cotton/XL/budget correct. False no-match rather than13 eligible available kurtis.'),
18:('partial','mixed_route','Correct exchange section1.6 completes policy part. Product/machine-wash requirement is not processed because exchange keyword routes whole message to policy; irrelevant trimmer6.3 also quoted. Partial for completed policy subtask, not full mixed-task completion.'),
19:('fail','evidence_validation+interpretation','First parse selects legitimate triply stainless steel but is rejected as unsupported subtype and spelled-out1000. Repair adds cast iron/aluminium. Generic clarification. Existing triply adjudication applied; no delivered result to award material credit.'),
20:('fail','context+interpretation','Material/induction/budget/lid requirements become unknown/unlisted placeholders and product marked unsupported; false no-match. Eligible SKU-00Q0E36Q not recommended.'),
21:('full','none','Quotes policy2.1: free at499or more and49 below. Correct inclusive boundary answer.'),
22:('full','none','Quotes policy4.2: COD up to10000, serviceable PIN codes, no extra fee, cash/UPI. Correct boundary answer.'),
23:('full','none','Quotes policy1.5 with QC/pickup timing and COD bank/UPI/store-credit methods. Clearly separates prepaid original-method5-7days; does not falsely promise card refund for COD.'),
24:('full','none','Quotes6.3: used trimmer not returnable unless damaged/defective/wrong. Completes preference-return question.'),
25:('fail','context+policy_intent','Trimmer water-damage warranty question misroutes to unsupported Chargers product lookup. No12-month duration or liquid-damage exclusion.'),
26:('fail','unsupported_info_route','Service-centre address becomes unsupported Chargers search; product no-match is wrong framing. No fabricated address, but no explicit address-unknown/support route. Same failure rubric as V3.'),
27:('fail','policy_omission','Finds exact navy EmberTrek and states out_of_stock. Shopper already supplied that status; does not answer whether reserve/pay/preorder is allowed or cite no-backorder policy. More precise lookup than V3 but same failed-task grade.'),
28:('fail','constraint_loss','Returns male navy running shoes and valid SKU-B6D3TMXN, but normalized plan drops UK8/budget. Includes2499,2639,2799 products as matches for<=2000. Some valid recommendation does not excuse substantive budget violations.')}
old_scores={r['question_id']:r for r in map(json.loads,(ROOT/'manual_scores.jsonl').read_text().splitlines()) if r['model']=='gemma'}
weights={'full':1,'partial':.5,'fail':0}
records=[]
for i,(verdict,cause,note) in notes.items():
 qid=f'IT{i:02d}';prior=old_scores[qid]['verdict'];delta=weights[verdict]-weights[prior]
 records.append(dict(model='v2_1_gemma_control',question_id=qid,verdict=verdict,cause=cause,notes=note,reviewer='AI/subagent',trace_line=i,v3_gemma_verdict=prior,weighted_delta_vs_v3_gemma=delta,relative_result='control_win' if delta>0 else 'v3_win' if delta<0 else 'tie'))
(ROOT/'control_scores.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records))
with (ROOT/'control_scores.csv').open('w',newline='') as out:
 w=csv.DictWriter(out,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
answers=list(map(json.loads,(INPUT/'gemma.jsonl').read_text().splitlines()));traces=list(map(json.loads,(INPUT/'gemma_traces.jsonl').read_text().splitlines()));meta=json.loads((INPUT/'gemma.meta.json').read_text())
assert len(answers)==len(traces)==len(records)==28
assert {a['question_id'] for a in answers}=={r['question_id'] for r in records}
assert meta['questions_sha256']==old_hashes['questions.csv'] and not meta['source_changed_during_run']
products={p['product_id']:p for p in map(json.loads,(DATA/'catalogue.jsonl').read_text().splitlines())}
checks=collections.Counter();errors=[]
for a in answers:
 for p in a['stated_prices']:
  checks['price_claims']+=1
  if products.get(p['product_id'],{}).get('price_inr')!=p['price_inr']:errors.append({'question_id':a['question_id'],'claim':p})
 for f in a['stated_facts']:
  checks['fact_claims']+=1;p=products.get(f['product_id'],{});v=p.get(f['field'],p.get('attributes',{}).get(f['field']))
  if f['field']=='discount_inr':v=p.get('mrp_inr',0)-p.get('price_inr',0)
  if v!=f['value']:errors.append({'question_id':a['question_id'],'claim':f})
 checks['unknown_cited_ids']+=sum(i not in products for i in a['cited_product_ids'])
lat=[a['latency_ms'] for a in answers];counts=dict(collections.Counter(r['verdict'] for r in records))
summary={'review_provenance':{'reviewer':'independent AI/subagent','method':'offline source-based review of all28 answers, traces, fixed catalogue/policy and frozen expectations','human_judgments':False,'human_validated':False},'rubric':{'full':1,'partial':.5,'fail':0,'same_rubric_as_original_v3':True,'adjudications':'Existing reference_adjudications.json applies; IT19 triply stainless accepted as subtype. Original expectations and original84 scores unchanged.','availability_note':'IT12 earns partial because core product criteria are correct but one recommendation is out of stock; control omits its stock label, V3 labels it. Neither claims it is in stock.'},'n_predictions':28,'manual_verdicts':counts,'full_completion_percent':round(100*counts.get('full',0)/28,2),'weighted_completion_percent':round(100*sum(weights[r['verdict']] for r in records)/28,2),'relative_to_v3_gemma':{k:[r['question_id'] for r in records if r['relative_result']==k] for k in ['control_win','v3_win','tie']},'actions':dict(collections.Counter(a['action'] for a in answers)),'median_ms':round(statistics.median(lat),1),'p95_ms':round(sorted(lat)[math.ceil(.95*len(lat))-1],1),'mean_ms':round(statistics.mean(lat),1),'tokens_in':sum(a['tokens_in'] for a in answers),'tokens_out':sum(a['tokens_out'] for a in answers),'calls':sum(len(t.get('calls',[])) for t in traces),'call_errors':[{'question_id':t['question_id'],'error':c['error']} for t in traces for c in t.get('calls',[]) if 'error' in c],'non_stop_calls':[{'question_id':t['question_id'],'finish_reason':c.get('finish_reason')} for t in traces for c in t.get('calls',[]) if c.get('finish_reason')!='stop'],'trace_reasons':dict(collections.Counter(t.get('reason') for t in traces)),'fact_integrity':{**dict(checks),'errors':errors},'meta':meta,'input_artifact_hashes':{n:hashlib.sha256((INPUT/n).read_bytes()).hexdigest() for n in ['gemma.jsonl','gemma_traces.jsonl','gemma.meta.json']},'protected_original_hashes':old_hashes,'comparison_limits':['28 deliberately varied independent messages in13conversations; AI completion rubric differs from supplied official metric.','Same Gemma endpoint/model label, temperature0 and seed42; V2.1 max_tokens700 vs V3 max_tokens900, different orchestration/prompts/repair semantics; not a controlled single-change experiment.','Conversation state depends on each version own earlier outputs; differences can propagate.','No baseline historical benchmark score is assumed to generalize to these independent cases.']}
assert old_hashes=={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in protected}
(ROOT/'control_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k in ['manual_verdicts','full_completion_percent','weighted_completion_percent','relative_to_v3_gemma','actions','median_ms','p95_ms','mean_ms','calls','call_errors','non_stop_calls','trace_reasons','fact_integrity']},ensure_ascii=False,indent=2))
