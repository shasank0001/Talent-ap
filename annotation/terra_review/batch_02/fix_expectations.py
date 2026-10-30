import json
from pathlib import Path
D=Path('annotation/terra_review/batch_02'); E=list(map(json.loads,open(D/'independent_expectations.jsonl'))); A=list(map(json.loads,open('phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant/data/catalogue.jsonl'))); B={x['product_id']:x for x in A}
for x in E:
 if not x['notes']:
  ids=x['acceptable_product_ids'] or x['clarify_candidate_ids']; examples=[f"{i}: {B[i]['title']}, selling price {B[i]['price_inr']}, stock {B[i]['stock_status']}" for i in ids[:3]]
  x['notes']=f"Catalogue search/filter for '{x['question_text']}' with earlier conversation constraints where applicable: {len(ids)} matching {'candidate' if x['expected_action']=='clarify' else 'answer'} IDs. " + '; '.join(examples) + ('. Required facts: '+json.dumps(x['required_facts'],ensure_ascii=False) if x['required_facts'] else '.')
with open(D/'independent_expectations.jsonl','w') as f:
 for x in E:f.write(json.dumps(x,ensure_ascii=False)+'\n')
from annotation.tools import validate
v=validate(E,'test',require_complete=False);print(v['valid'],v['errors'])
