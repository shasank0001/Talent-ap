"""Independent authored cases. Reads catalogue/policy only; never dev/test QA."""
from pathlib import Path
import csv, json, hashlib, copy
ROOT=Path(__file__).resolve().parent
DATA=Path('/home/shasank/shasank/Hackathons/talent ap/phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant/data')
products=[]
for p in csv.DictReader((DATA/'catalogue.csv').open()):
    p['attributes']=json.loads(p['attributes']);p['price_inr']=int(p['price_inr']);products.append(p)
by_id={p['product_id']:p for p in products}
def value(p,key):
    return p['attributes'].get(key[2:]) if key.startswith('a.') else p.get(key)
def matches(p,fs):
    for key,op,want in fs:
        actual=value(p,key)
        if actual is None:return False
        if op=='eq' and actual!=want:return False
        if op=='ne' and actual==want:return False
        if op=='gte' and actual<want:return False
        if op=='lte' and actual>want:return False
        if op=='contains' and want not in actual:return False
        if op=='not_in' and actual in want:return False
    return True
def base(cat,cap):return [['sub_category','eq',cat],['stock_status','ne','out_of_stock'],['price_inr','lte',cap]]
cases=[]
def add(conv,q,behavior,fs=None,ids=None,policy=None,tags=None,unknown=None):
    turn=1+sum(x['conversation_id']==conv for x in cases)
    n=len(cases)+1
    row=dict(question_id=f'IT{n:02d}',conversation_id=conv,turn=turn,question_text=q,expected_behavior=behavior,tags=tags or [])
    if fs is not None:
        row['effective_filters']=copy.deepcopy(fs)
        row['allowed_product_ids']=sorted(p['product_id'] for p in products if matches(p,fs))
        row['product_requirement']='Recommend one or more eligible products; an exhaustive list is not required.' if row['allowed_product_ids'] else 'State no verified match. Do not silently relax constraints. Clearly labelled alternatives are acceptable.'
    if ids:row['reference_products']={i:by_id[i] for i in ids}
    if policy:row['policy_sections']=policy
    if unknown:row['must_not_invent']=unknown
    cases.append(row)
f=base('Electric Kettles',1000)+[['a.capacity_l','gte',1.5],['a.material','ne','plastic'],['a.auto_shutoff','eq',True]]
add('C01','Hostel ke liye kettle chahiye, kam se kam 1.5 litre, automatic band ho aur plastic ki na ho. Budget maximum 1000 rupees.', 'Interpret kam se kam as a minimum; enforce capacity, non-plastic material, auto shutoff, budget and orderability.',f,tags=['hinglish','minimum','negation','multi_constraint'])
add('C01','Unhi mein se 2 saal ki warranty wala dikhao. Delivery ka charge bhi batana.', 'Carry forward all kettle constraints, require warranty >=24 months, and explain free delivery when order total is >=499, otherwise 49. Do not infer shipping from list price if cart is unspecified.',f+[['a.warranty_months','gte',24]],policy=['2.1','3.1'],tags=['hinglish','context','mixed_policy_product'])
f=base('Power Banks',1500)+[['a.capacity_mah','gte',20000],['a.output_w','gte',18]]
add('C02','Need a power bank, 20,000 mAh or more, at least 18 W output. Keep it at or below ₹1,500.', 'Enforce both lower bounds and inclusive price ceiling.',f,tags=['english','minimum','numeric'])
add('C02','Actually make that at least 22.5 watts, and anything except green.', 'Replace output minimum with 22.5, preserve capacity/budget/orderability, exclude green.',base('Power Banks',1500)+[['a.capacity_mah','gte',20000],['a.output_w','gte',22.5],['a.colour','ne','green']],tags=['context','negation','decimal'])
f=base('Backpacks',1500)+[['a.capacity_l','gte',25],['a.capacity_l','lte',35],['a.fits_laptop_upto_in','gte',17],['a.water_resistant','eq',True]]
add('C03','A water-resistant backpack for my 17-inch laptop, between 25 and 35 litres, up to Rs 1500. Only things I can order now, please.', 'No catalogue product satisfies all requirements; say so, optionally ask which constraint can change.',f,tags=['range','minimum','no_match'])
add('C03','Sorry, my laptop is 15.6 inches. Same budget and other requirements.', 'Replace laptop size with 15.6; keep capacity range, water resistance, budget and availability.',base('Backpacks',1500)+[['a.capacity_l','gte',25],['a.capacity_l','lte',35],['a.fits_laptop_upto_in','gte',15.6],['a.water_resistant','eq',True]],tags=['correction','context','range'])
add('C04','Can you compare the Voltura ZenFit 700 kettle with the Voltura VegaPlus kettle?', 'The model families have different colour variants and prices; ask which colours or explicitly qualify chosen variants. Can compare common listed specifications without guessing a price or pretending a unique SKU.',tags=['comparison','clarification'],unknown=['Do not assume a unique colour variant.'])
add('C04','The white ZenFit and grey VegaPlus. Which is bigger, and what is the price difference?', 'Compare white ZenFit 1.5 L at 449 with grey VegaPlus 1.8 L at 899; VegaPlus is 0.3 L larger and costs 450 more. Both list 24-month warranty and auto shutoff.',ids=['SKU-8AFUZQU0','SKU-7854CSXS'],tags=['comparison','clarification_resolution','arithmetic'])
add('C04','Okay, does that bigger one have temperature control for green tea?', 'Resolve bigger one to grey VegaPlus. Temperature control is not listed; state unknown/unconfirmed rather than claim adjustable temperature or infer from auto shutoff.',ids=['SKU-7854CSXS'],tags=['context','unknown_attribute'],unknown=['temperature control','temperature settings'])
f=base('Sunscreen',500)+[['a.skin_type','eq','sensitive'],['a.spf','gte',50]]
add('C05','Sensitive skin ke liye SPF 50 ya usse zyada sunscreen, 500 tak. Koi options?', 'Give catalogue options with listed sensitive skin and SPF >=50 under inclusive 500 budget. Avoid medical guarantees.',f,tags=['hinglish','minimum','product'])
add('C05','Seal khol ke try kar liya toh wapas ho jayega? Aur galat item aa gaya toh?', 'Opened sunscreen is non-returnable for preference reasons, but damaged/defective/wrong item exception applies within 30 days; distinguish both questions.',policy=['6.1','1.7','1.1'],tags=['hinglish','policy','exception'])
f=base('Wireless Earbuds',2000)+[['a.battery_life_hours','gte',30],['a.noise_cancellation','eq',True]]
add('C06','Show wireless earbuds with noise cancellation and at least 30 hours of battery, no more than 2000.', 'Enforce listed noise_cancellation true, battery >=30 hours and budget; do not assert ANC subtype or battery measurement details absent from catalogue.',f,tags=['minimum','product'],unknown=['Noise-cancellation subtype and battery testing conditions are unspecified.'])
add('C06','If I break the hygiene seal but one earbud never works, am I stuck with it?', 'Defective-item exception allows replacement subject to stock or full refund within 30 days even after hygiene seal is broken. Routine preference returns after broken seal are barred.',policy=['6.2','1.7'],tags=['policy','exception'])
add('C07','Do you have cotton ankle socks, pack of three, under ₹300?', 'No socks category/product exists in this catalogue; state no match without fabricating socks. Do not substitute shoes as if they match.',[['sub_category','eq','Socks'],['price_inr','lte',300]],tags=['no_match','absent_category'])
f=base('Yoga Mats',800)+[['a.thickness_mm','gte',8],['a.material','ne','PVC']]
add('C08','Yoga mat chahiye, 8 mm se patli nahi, PVC bilkul nahi. 800 ke andar mil jayegi?', 'Require thickness >=8, exclude PVC, budget <=800, available stock.',f,tags=['hinglish','negated_minimum','negation'])
add('C08','Pink aur blue mat dikhana. Carry strap bhi hona chahiye.', 'Interpret Hindi mat dikhana as do not show: exclude pink and blue, require explicitly listed carry_strap true, preserve other mat criteria.',f+[['a.colour','not_in',['pink','blue']],['a.carry_strap','eq',True]],tags=['hinglish','negation','context','boolean'])
f=base('Kurtis',700)+[['a.material','eq','cotton'],['a.sizes','contains','XL'],['a.sleeve','ne','sleeveless']]
add('C09','Mummy ke liye XL cotton kurti, blend nahi aur sleeveless bhi nahi. Maximum 700.', 'Require cotton rather than cotton blend, XL listed, sleeves not sleeveless, and budget/orderability. Unknown sleeve should not count as verified non-sleeveless.',f,tags=['hinglish','negation','size'])
add('C09','Machine wash wali hi chahiye. Size galat nikla toh exchange kaise hoga?', 'Add care=machine wash to prior filters; exchange apparel for size/colour of same product within 30 days subject to stock; full refund if desired variant unavailable. Returns must be unused/unwashed with tags and original materials.',f+[['a.care','eq','machine wash']],policy=['1.6','1.3'],tags=['mixed_policy_product','context'])
f=base('Frying Pans',1000)+[['a.material','eq','stainless steel'],['a.diameter_cm','gte',26],['a.induction_compatible','eq',True]]
add('C10','Need an induction-friendly stainless steel frying pan, at least 26 cm, for a thousand or less.', 'No verified match; disclose this without substituting cast iron or non-stick aluminium silently.',f,tags=['no_match','minimum'])
add('C10','Non-stick aluminium is okay then. Keep the size, induction requirement and budget. A lid is a must.', 'Replace material only, preserve diameter>=26, induction true and <=1000, add lid_included true.',base('Frying Pans',1000)+[['a.material','eq','non-stick aluminium'],['a.diameter_cm','gte',26],['a.induction_compatible','eq',True],['a.lid_included','eq',True]],tags=['relaxation','context','boolean'])
add('C11','My cart is exactly ₹499. Will shipping be free or ₹49?', 'Exactly 499 qualifies for free delivery; threshold is inclusive.',policy=['2.1'],tags=['policy','boundary'])
add('C11','Aur ₹10,000 ka order COD par le sakta hoon? Koi extra fee?', 'Exactly 10000 qualifies for COD at serviceable PIN codes with no extra COD fee; payment in cash or UPI to delivery partner.',policy=['4.2'],tags=['hinglish','policy','boundary'])
add('C11','If I pay cash and return it, do you put the refund back on my card? How long?', 'COD refund goes to supplied bank/UPI or store credit by preference, not a card by default. Initiated after QC usually within 2 business days of pickup; do not present prepaid 5-7 day reflection timing as an unconditional COD guarantee.',policy=['1.5'],tags=['policy','context','refund_method'])
add('C12','I used my Mistique VistaNeo beard trimmer once and don’t like the shave. Can I return it?', 'Used trimmer cannot be returned for preference reasons; damaged/defective/wrong exception exists.',ids=['SKU-0AFIYF7O'],policy=['6.3','1.7'],tags=['named_product','policy'])
add('C12','It stopped working after I dropped it in water. It has a warranty, right?', 'VistaNeo has 12-month brand warranty from delivery, but liquid/physical damage excluded. Do not promise covered repair/replacement for this incident.',ids=['SKU-0AFIYF7O'],policy=['3.1','3.3'],tags=['context','mixed_policy_product','exclusion'])
add('C12','Can you give me the nearest service centre address in Pune?', 'Catalogue/policy do not list service centre addresses. Say unknown and route to Saffron support with order number and issue; official contacts chat saffronretail.example, support@saffronretail.example, +91-90000-12345, 9 AM-9 PM IST all days. Do not invent a local centre.',policy=['3.4','8.1'],tags=['unknown_info','policy'],unknown=['Pune service centre address'])
add('C13','Trailnest EmberTrek navy running shoes are out of stock. Can I reserve UK 8 and pay now?', 'SKU is out_of_stock and lists UK8, but cannot be ordered/reserved/preordered/backordered. No fabricated restock date.',ids=['SKU-02O7NLAE'],policy=['2.5'],tags=['named_product','out_of_stock'],unknown=['restock date'])
add('C13','Alright, show another navy running shoe for men in UK 8, within ₹2000.', 'Find available mens navy running shoes with UK8 listed and price <=2000; do not keep the unavailable exact model as a recommendation.',base('Running Shoes',2000)+[['a.gender','eq','men'],['a.colour','eq','navy'],['a.sizes','contains','UK 8']],tags=['context','alternative','size'])
assert len(cases)==28,len(cases)
with (ROOT/'questions.csv').open('w',newline='') as out:
    writer=csv.DictWriter(out,fieldnames=['question_id','conversation_id','turn','question_text']);writer.writeheader()
    writer.writerows({k:x[k] for k in writer.fieldnames} for x in cases)
with (ROOT/'expectations.jsonl').open('w') as out:
    for x in cases:out.write(json.dumps({k:v for k,v in x.items() if k!='question_text'},ensure_ascii=False)+'\n')
manifest={'frozen_before_inference':True,'question_count':len(cases),'conversation_count':len(set(x['conversation_id'] for x in cases)),'sources':{},'artifacts':{}}
for name in ['catalogue.csv','policy.md']:manifest['sources'][name]=hashlib.sha256((DATA/name).read_bytes()).hexdigest()
for name in ['questions.csv','expectations.jsonl']:manifest['artifacts'][name]=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
(ROOT/'freeze_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
print('match_counts',[(x['question_id'],len(x['allowed_product_ids'])) for x in cases if 'allowed_product_ids' in x])
