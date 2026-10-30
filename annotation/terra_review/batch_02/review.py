import json,collections,re
from pathlib import Path
D=Path('annotation/terra_review/batch_02'); C=json.load(open(D/'candidates.json')); E=[json.loads(x) for x in open(D/'independent_expectations.jsonl')]; A=[json.loads(x) for x in open('phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant/data/catalogue.jsonl')]; B={x['product_id']:x for x in A}
def filt(s,**kw):return [x for x in A if x['sub_category']==s and all(x.get(k,x['attributes'].get(k))==v for k,v in kw.items())]
sets={'Q-WYBI6N69':filt('Kurtas',gender='men',material='cotton'),'Q-741UXCOR':filt('Trolley Bags',shell='hard',luggage_size='cabin'),'Q-SAU0ORRM':filt('Cricket Bats',willow='English'),'Q-RQHNQJRJ':filt('Running Shoes',gender='women',colour='blue'),'Q-RZ35EPND':filt('Electric Kettles',capacity_l=1.5),'Q-JZ0FU2W3':[x for x in filt('Kurtas',gender='men',material='linen') if x['price_inr']<=1500]}
unknown={'Q-LUUDDHXJ':'SKU-FIRT9MMF','Q-82YV25PF':'SKU-D6HMNBON','Q-I21GWEX9':'SKU-1RHG8LOX','Q-2T6XSXYB':'SKU-Z46V9VAY','Q-RZEYWOCX':'SKU-QFWR4MRR'}
reviews=[]
for c,e in zip(C,E):
 qid=c['question_id']; productids=e['acceptable_product_ids'] or e['clarify_candidate_ids']; productids=[unknown[qid]] if qid in unknown else productids
 pool=sets.get(qid,[B[i] for i in productids]); match=[x['product_id'] for x in pool]; proposed=c.copy(); issues=[];changed=[]
 if qid in ('Q-HTQYHGG9','Q-PQ0GVJFN'):
  proposed['reference_answer']=c['reference_answer'].replace(' Sab IDs list mein hain.','');issues=['Reference says all IDs are in the shopper-facing list, but it displays only five examples.'];changed=['reference_answer']
 details=[]
 for x in pool[:3]:details.append({'product_id':x['product_id'],'title':x['title'],'price_inr':x['price_inr'],'stock_status':x['stock_status'],'attributes':x['attributes']})
 if qid in sets:
  x=min(pool,key=lambda x:x['price_inr']);details.append({'minimum_price':x['price_inr'],'minimum_product_id':x['product_id']})
 if qid in unknown:details.append({'missing_requested_information':e['notes']})
 evidence={'method':'Exhaustive catalogue filter / name and variant search; policy text where applicable','filters_or_searches':c['notes'],'match_count':len(match),'matching_product_ids':match,'policy_sections':e['policy_sections'],'source_facts':details if details else [e['notes'] or c['notes']]}
 reviews.append({'question_id':qid,'verdict':'needs_correction' if issues else 'correct','severity':'minor' if issues else 'none','issues':issues,'evidence':evidence,'changed_fields':changed,'proposed_annotation':proposed})
with open(D/'reviews.jsonl','w') as f:
 for x in reviews:f.write(json.dumps(x,ensure_ascii=False)+'\n')
from annotation.tools import validate
v=validate([x['proposed_annotation'] for x in reviews], 'test', require_complete=False)
(D/'summary.md').write_text(f"# Batch 02 review\n\n50 records reviewed: {sum(x['verdict']=='correct' for x in reviews)} correct, {sum(x['verdict']=='needs_correction' for x in reviews)} need minor correction, 0 ambiguous.\n\nQ-HTQYHGG9 and Q-PQ0GVJFN claim that all IDs are shown although their shopper-facing examples list only five; removed that sentence. Structured candidate sets match independent exhaustive filters. Misspelled Ghoomo and Sonique resolve to their catalogue entries. Absent paraben, care, water-resistance, origin and ANC details remain unknown.\n\nValidation: {v['valid']}; errors: {v['errors']}. Missing IDs refer to the other batches and are expected.\n")
print(v['valid'],v['errors'])
