import json,copy,collections
from pathlib import Path
D=Path('annotation/terra_review/batch_03'); E=[json.loads(s) for s in open(D/'independent_expectations.jsonl')]; C=json.load(open(D/'candidates.json')); A=[json.loads(s) for s in open('phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant/data/catalogue.jsonl')]; by={p['product_id']:p for p in A}
extras={'Q-LWY12PK8':lambda p:p['sub_category']=='Sunscreen' and p['attributes'].get('spf')==50 and p['stock_status']!='out_of_stock','Q-7Y6WIS2G':lambda p:p['sub_category']=='Calculators' and p['attributes'].get('calculator_type')=='scientific','Q-TQ7CEURV':lambda p:p['sub_category']=='Hair Dryers' and p['attributes'].get('wattage_w')==2000 and p['stock_status']!='out_of_stock','Q-N9GGNMY1':lambda p:p['sub_category']=='Jigsaw Puzzles' and p['attributes'].get('pieces')==1000}
R=[]
for e,c in zip(E,C):
 qid=e['question_id']; prop=copy.deepcopy(c); issues=[]; changes=[]
 if qid=='Q-AMWY5I08':
  issues=['Notes claim nine distinct prices; two earbuds cost ₹1,049, so there are eight distinct prices.']; prop['notes']=prop['notes'].replace('9 distinct prices','8 distinct prices');changes=['notes']
 if qid in ('Q-7REIEJUB','Q-OO16NDEH','Q-3A1BK8Z0'):
  issues=['Reference promises a complete ID list although the shopper-facing text supplies only examples.']; prop['reference_answer']=prop['reference_answer'].replace(' Poori list IDs mein hai.','').replace(' Sab IDs list mein hain.','');changes=['reference_answer']
 matches=e['clarify_candidate_ids'] or e['acceptable_product_ids']
 if qid=='Q-XSZ6NVAF':matches=['SKU-EFLQTAG1']
 if qid in extras:matches=[p['product_id'] for p in A if extras[qid](p)]
 if qid=='Q-CSR04HLM':method='Exhaustive Kids School Shoes filter: 40 items, black 21, white 19, no red.'
 elif qid=='Q-WCXL9NPW':method='Exhaustive Running Shoes filter price_inr < 500, zero results.'
 else:method=e['notes']
 facts=[{'product_id':i,'title':by[i]['title'],'price_inr':by[i]['price_inr'],'mrp_inr':by[i]['mrp_inr'],'stock_status':by[i]['stock_status'],'attributes':by[i]['attributes']} for i in matches]
 evidence={'method':'Independent catalogue and policy review against README §§3, 4, 6','filters_or_searches':method,'match_count':len(matches),'matching_product_ids':matches,'policy_sections':e['policy_sections'],'source_facts':facts or [e['notes']]}
 R.append({'question_id':qid,'verdict':'needs_correction' if issues else 'correct','severity':'minor' if issues else 'none','issues':issues,'evidence':evidence,'changed_fields':changes,'proposed_annotation':prop})
with open(D/'reviews.jsonl','w') as f:
 for x in R:f.write(json.dumps(x,ensure_ascii=False)+'\n')
from annotation.tools import validate
v=validate([r['proposed_annotation'] for r in R],'test',require_complete=False)
with open(D/'validation.json','w') as f:json.dump(v,f,indent=2)
with open(D/'summary.md','w') as f:f.write('# Batch 03 review\n\n50 questions: %s correct, %s need minor corrections, 0 ambiguous.\n\nCorrections: white earbuds notes count eight distinct prices; three browsing references incorrectly promise an ID list absent from shopper-facing prose. Answers and product sets otherwise agree with independent review. Refusal evidence may include the identified product; discount_inr is equivalent to MRP minus selling price.\n\nValidation: %s; %s errors.\n'%(sum(r['verdict']=='correct' for r in R),sum(r['verdict']=='needs_correction' for r in R),v['valid'],len(v['errors'])))
print('validation',v['valid'],v['errors'])
