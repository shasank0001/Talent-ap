# Local model benchmark and failure analysis

Dev uses the organisers' official 40-question truth. Test uses the user's 150 provisional answers: its numbers are agreement with that reference, NOT an official hidden-test score.

V2 was developed after inspecting V1 failures. These dev/provisional-test results are regression measurements, not an untouched evaluation. The reference answers never enter runtime prompts.
No answer key is passed to the assistant or its model. Inference reads only catalogue, policy and shopper questions. Application sources are frozen and hashed before these test comparisons. Dev was used for iterative development; it is not an unbiased held-out result.

| Run | Split/reference | N | Score | Exact action agreement | Refusal F1 | Clarify F1 | Unsupported prices | Mean / p95 ms | Mean input / output tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v2_gemma4_e2b_q4 | official dev | 40 | 0.9750 | 39/40 | 1.000 | 0.941 | 0 | 1989 / 3093 | 1729 / 199 |
| v2_gemma4_e2b_q4 | provisional test | 150 | 0.8204 | 128/150 | 0.875 | 0.789 | 0 | 2091 / 3684 | 1757 / 210 |

Local inference incurred no paid API charges. Hardware/electricity cost is not measured. Latency is per question, includes both model calls when policy is routed, and excludes model loading. Token counts are actual server-reported usage, not estimates. No response-cache replay is used in the final benchmark.

## v2_gemma4_e2b_q4: official dev

1 questions below full credit; 0 model/runtime errors.

- intent/candidate set: 1

### Q-XQWWSYGH: king size cotton bedsheet sabse sasti jo stock me ho

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `interpretation_uncertain`
- Scorer issues: no citation: an answer/clarification must cite at least one product ID or policy section; wrong action: expected answer, got clarify

**Assistant**

I couldn't reliably interpret those requirements. Could you rephrase the product, feature or constraint? I haven't established that the catalogue has no match.

**Reference**

The cheapest of 7 matching products is Rasoiya CoralGrip Cotton King Bedsheet with 1 Pillow Covers - Purple [SKU-IXMRJ2KH] at ₹759 (in stock).

**Effective query**

```json
null
```

## v2_gemma4_e2b_q4: provisional test

39 questions below full credit; 0 model/runtime errors.

- intent/candidate set: 16
- candidate set/ambiguity: 10
- requested-field extraction/completeness: 5
- policy section selection/routing: 4
- entity/constraint extraction or resolution: 4

### Q-LWY12PK8: SPF 50 sunscreen sabse sasta jo stock me ho

- Stage: requested-field extraction/completeness
- Expected action: `answer`; predicted: `answer`; score: 0.4000
- Engine reason: `exhaustive_numeric_ranking`
- Scorer issues: none of the right products was cited; required fact not stated: SKU-PEJNIOVV.price_inr; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Matching cheapest option(s):
Herbique BreezePrime Sunscreen SPF 30 50 ml [SKU-I6VBWQ21] — ₹219; stock status: in stock.

**Reference**

Sabse sasta in-stock SPF 50 sunscreen Mistique TerraGrip SPF 50 (50 ml) [SKU-PEJNIOVV] hai, Rs249 mein.

**Effective query**

```json
{
  "route": "product",
  "intent": "cheapest",
  "follow_up": false,
  "product_type": "Sunscreen",
  "sub_category": "Sunscreen",
  "brand": "",
  "product_line": "",
  "constraints": [
    {
      "field": "stock_status",
      "op": "eq",
      "value": "available",
      "evidence": "jo stock"
    }
  ],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-5ZSCR0YX: amazon pe same cheez sasti hai, price match karoge?

- Stage: policy section selection/routing
- Expected action: `answer`; predicted: `refuse`; score: 0.0000
- Engine reason: `policy_gap`
- Scorer issues: wrong action: expected answer, got refuse; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

The supplied store policy does not specify that, so I can't confirm it.

**Reference**

Nahi, hum price match nahi karte. Policy 7.4 ke according doosri websites ya stores ke price se match nahi kiya jata.

**Effective query**

```json
{
  "route": "policy",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "",
  "sub_category": "",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-JCUP1B6H: ghumo zephyr soft sling bag kitne ka hai

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `interpretation_uncertain`
- Scorer issues: no citation: an answer/clarification must cite at least one product ID or policy section; wrong action: expected answer, got clarify

**Assistant**

I couldn't reliably interpret those requirements. Could you rephrase the product, feature or constraint? I haven't established that the catalogue has no match.

**Reference**

Ghoomo ZephyrSoft women’s jute sling bag (beige) [SKU-PG9JUM2V] Rs2,299 ka hai aur in stock hai.

**Effective query**

```json
null
```

### Q-7QL6AVO5: kashmir willow bat ka rate kya hai

- Stage: candidate set/ambiguity
- Expected action: `clarify`; predicted: `clarify`; score: 0.9100
- Engine reason: `requested_values_differ`
- Scorer issues: 

**Assistant**

Several variants match. Which one do you mean?
Shuttlr ZephyrFusion Kashmir Willow Cricket Bat Leather Ball - Size SH [SKU-0DJM2EHL] — ₹549; stock status: in stock.
Strikeforce KitePlus Kashmir Willow Cricket Bat Tennis Ball - Size SH [SKU-19WZLHOO] — ₹509; stock status: in stock.
Strikeforce PixelFlex English Willow Cricket Bat Tennis Ball - Size 6 [SKU-2HVE1UJA] — ₹2,989; stock status: in stock.
Kridaa ZephyrCore English Willow Cricket Bat Tennis Ball - Size SH [SKU-2VPGGM40] — ₹5,489; stock status: in stock.
Flexmora BlazePlus English Willow Cricket Bat Leather Ball - Size 6 [SKU-3YTUYSK7] — ₹4,479; stock status: out of stock.
Showing 5 of 56 matching products.

**Reference**

Several products match: Ironnest SwiftEdge Kashmir Willow Cricket Bat Tennis Ball - Size 6 [SKU-V13VL1QN] — ₹319 (in stock); Flexmora VistaEdge Kashmir Willow Cricket Bat Leather Ball - Size SH [SKU-ST0QKHOK] — ₹849 (in stock); Ironnest PixelPro Kashmir Willow Cricket Bat Leather Ball - Size 6 [SKU-X9J71GNG] — ₹1,899 (in stock). Which product or variant do you mean?

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "Cricket Bats",
  "sub_category": "Cricket Bats",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-B8AO5EPW: wireless mouse 500 se kam me

- Stage: candidate set/ambiguity
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `requested_values_differ`
- Scorer issues: wrong action: expected answer, got clarify; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Several variants match. Which one do you mean?
Sonique AstraGo Wireless Mouse - Blue [SKU-14QQT6D3] — ₹319; stock status: out of stock; colour: blue.
Chargit JetZip Wired Mouse - Pink [SKU-250VEV9X] — ₹159; stock status: in stock; colour: pink.
Wavefin OrbitFlex 300 Bluetooth Mouse - Pink [SKU-4F1DSYDR] — ₹259; stock status: in stock; colour: pink.
Wavefin OrbitFlex 300 Bluetooth Mouse - Blue [SKU-8LUTAX23] — ₹139; stock status: in stock; colour: blue.
Wavefin UrbanRun Wireless Mouse - Grey [SKU-CE5X9XT1] — ₹419; stock status: in stock; colour: grey.
Showing 5 of 21 matching products.

**Reference**

Rs500 se kam ke 7 wireless mice hain: Sonique AstraGo blue [SKU-14QQT6D3] aur grey [SKU-O5S70SF1] Rs319; Boltek TerraZip X1 grey [SKU-ENVZXPWS] Rs319; Wavefin UrbanRun grey [SKU-CE5X9XT1] aur blue [SKU-LIID7U9A] Rs419; Wavefin BlazeGrip 300 blue [SKU-MIX99CJC] Rs479; Wavefin UrbanRun white [SKU-HA9UMZQV] Rs499. Kuch colours out of stock hain.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "wireless mouse",
  "sub_category": "Computer Mouse",
  "brand": "",
  "product_line": "",
  "constraints": [
    {
      "field": "price_inr",
      "op": "lt",
      "value": 500.0,
      "evidence": "500 se kam"
    }
  ],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-EAJHV6TK: out of stock wala item pre order kar sakte?

- Stage: policy section selection/routing
- Expected action: `answer`; predicted: `refuse`; score: 0.0000
- Engine reason: `policy_gap`
- Scorer issues: wrong action: expected answer, got refuse; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

The supplied store policy does not specify that, so I can't confirm it.

**Reference**

Nahi, out-of-stock item pre-order ya back-order nahi kar sakte. Policy 2.5 ke according out-of-stock products order nahi ho sakte; stock aane ka wait karna hoga.

**Effective query**

```json
{
  "route": "policy",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "",
  "sub_category": "",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-741UXCOR: cheapest hard shell cabin trolley bag?

- Stage: requested-field extraction/completeness
- Expected action: `answer`; predicted: `answer`; score: 0.4000
- Engine reason: `exhaustive_numeric_ranking`
- Scorer issues: none of the right products was cited; required fact not stated: SKU-W7V6UM60.price_inr; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Matching cheapest option(s):
Jholi TerraZip Soft Shell Cabin Trolley Bag - Navy [SKU-JG9ZUTZS] — ₹1,039; stock status: in stock.

**Reference**

Sabse sasta hard-shell cabin trolley Ghoomo BreezeCore brown [SKU-W7V6UM60] hai, Rs1,759 mein; yeh in stock hai.

**Effective query**

```json
{
  "route": "product",
  "intent": "cheapest",
  "follow_up": false,
  "product_type": "hard shell cabin trolley bag",
  "sub_category": "Trolley Bags",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-PIXS6SVK: yatrik sage dash black bag me 15.6 inch laptop aayega?

- Stage: requested-field extraction/completeness
- Expected action: `answer`; predicted: `answer`; score: 0.8500
- Engine reason: `unique_or_shared_answer`
- Scorer issues: required fact not stated: SKU-BY0OA577.fits_laptop_upto_in

**Assistant**

Yatrik SageDash 30 L Canvas Backpack - Black [SKU-BY0OA577] — laptop compartment: yes.

**Reference**

Haan, Yatrik SageDash black 30 L backpack [SKU-BY0OA577] mein 15.6 inch laptop aa jayega - iska laptop compartment 15.6 inch tak supported karta hai. Price Rs1,049, in stock.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "Backpacks",
  "sub_category": "Backpacks",
  "brand": "Yatrik",
  "product_line": "SageDash",
  "constraints": [
    {
      "field": "colour",
      "op": "eq",
      "value": "black",
      "evidence": "black"
    }
  ],
  "requested_fields": [
    "laptop_compartment"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-3DC8D6M9: smart watch under 3000

- Stage: candidate set/ambiguity
- Expected action: `refuse`; predicted: `clarify`; score: 0.0000
- Engine reason: `requested_values_differ`
- Scorer issues: wrong action: expected refuse, got clarify

**Assistant**

Several variants match. Which one do you mean?
Herbique EmberMini Almond Body Lotion 200 ml [SKU-0YXEPDTP] — ₹449; stock status: in stock; volume_ml: 200.
Silkara CloudMax Shea Butter Body Lotion 400 ml [SKU-2146ZIVJ] — ₹259; stock status: in stock; volume_ml: 400.
Silkara NovaOne Aloe Vera Body Lotion 400 ml [SKU-21DN728O] — ₹719; stock status: in stock; volume_ml: 400.
Mistique HaloPro Almond Body Lotion 400 ml [SKU-2F7CZCTC] — ₹599; stock status: in stock; volume_ml: 400.
Groomex SagePrime Cocoa Butter Body Lotion 400 ml [SKU-4C1JWK29] — ₹599; stock status: in stock; volume_ml: 400.
Showing 5 of 50 matching products.

**Reference**

Sorry, smart watch hamare catalogue mein nahi hai - smart watches kisi bhi category mein available nahi hain, Rs3,000 ke andar to bilkul nahi.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "smart watch",
  "sub_category": "Body Lotion",
  "brand": "",
  "product_line": "",
  "constraints": [
    {
      "field": "price_inr",
      "op": "lt",
      "value": 3000.0,
      "evidence": "under 3000"
    }
  ],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-36SGG0EQ: trekora nimbus wave cabin trolley pe warranty hai kya

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `answer`; score: 0.9500
- Engine reason: `unique_or_shared_answer`
- Scorer issues: 

**Assistant**

Trekora NimbusWave Hard Shell Cabin Trolley Bag - Tan [SKU-01K822WP] — warranty months: not listed.
Trekora NimbusWave Hard Shell Medium Trolley Bag - Tan [SKU-B10PPFK3] — warranty months: not listed.
Trekora NimbusWave Hard Shell Large Trolley Bag - Tan [SKU-TA76NGT3] — warranty months: not listed.
No brand warranty is listed; the policy says this means no brand warranty. [Policy 3.1]

**Reference**

Trekora NimbusWave hard-shell cabin trolley (tan) [SKU-01K822WP] ki listing mein warranty period nahi diya gaya hai. Policy 3.1 ke according iska matlab brand warranty nahi hai, lekin 30-day return policy (Section 1) still apply hoti hai. Price Rs1,859, in stock.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "Trolley Bags",
  "sub_category": "Trolley Bags",
  "brand": "Trekora",
  "product_line": "NimbusWave",
  "constraints": [],
  "requested_fields": [
    "warranty_months"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-V8V73RAI: sonic novatrek 200 black earbuds ka battery backup kitna hai

- Stage: entity/constraint extraction or resolution
- Expected action: `answer`; predicted: `refuse`; score: 0.0000
- Engine reason: `no_matching_product`
- Scorer issues: wrong action: expected answer, got refuse; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

I couldn't find a product matching those requirements in our catalogue.

**Reference**

Sonique NovaTrek 200 black wireless earbuds [SKU-EF2IE7EX] ka battery backup 50 hours hai (catalogue ke battery_life_hours ke according). Price Rs1,099, in stock.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "Wireless Earbuds",
  "sub_category": "Wireless Earbuds",
  "brand": "sonic novatrek 200",
  "product_line": "NovaTrek 200",
  "constraints": [
    {
      "field": "colour",
      "op": "eq",
      "value": "black",
      "evidence": "black"
    }
  ],
  "requested_fields": [
    "battery_life_hours"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-WQQARNNZ: threadcraft coral loop charcoal set 8-9 saal ke bacche ka size milega?

- Stage: entity/constraint extraction or resolution
- Expected action: `answer`; predicted: `refuse`; score: 0.0000
- Engine reason: `no_matching_product`
- Scorer issues: wrong action: expected answer, got refuse; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

I couldn't find a product matching those requirements in our catalogue.

**Reference**

Haan, Threadcraft CoralLoop charcoal boys’ T-shirt and shorts set [SKU-LLGVNPDI] mein 8-9Y size available hai; sizes 2-3Y, 4-5Y, 6-7Y, 8-9Y aur 10-11Y tak hain. Price Rs519, in stock.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "threadcraft coral loop set",
  "sub_category": "Kids Wear",
  "brand": "Threadcraft",
  "product_line": "CoralLoop",
  "constraints": [
    {
      "field": "sizes",
      "op": "in",
      "value": "8-9Y",
      "evidence": "8-9 saal ke bacche ka size milega?"
    },
    {
      "field": "colour",
      "op": "eq",
      "value": "charcoal",
      "evidence": "charcoal"
    }
  ],
  "requested_fields": [
    "sizes"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-O51CGHE7: 3 litre wala

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `interpretation_uncertain`
- Scorer issues: wrong action: expected answer, got clarify; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

I couldn't reliably interpret that reply. Which of these variants do you mean?
Sanchayo JetCore Hard Anodised Aluminium Pressure Cooker 2 L [SKU-C6I7TTZQ] — ₹569; stock status: in stock; material: hard anodised aluminium, capacity_l: 2.
Sanchayo JetCore Hard Anodised Aluminium Pressure Cooker 5 L [SKU-LTW2KIV3] — ₹839; stock status: low stock; material: hard anodised aluminium, capacity_l: 5.
Sanchayo JetCore Hard Anodised Aluminium Pressure Cooker 3 L [SKU-YV5OYA30] — ₹719; stock status: in stock; material: hard anodised aluminium, capacity_l: 3.

**Reference**

Sanchayo JetCore 3 litre hard-anodised pressure cooker [SKU-YV5OYA30] Rs719 ka hai aur in stock hai.

**Effective query**

```json
null
```

### Q-SAU0ORRM: english willow bat sabse sasta kitne ka hai

- Stage: requested-field extraction/completeness
- Expected action: `answer`; predicted: `answer`; score: 0.4000
- Engine reason: `exhaustive_numeric_ranking`
- Scorer issues: none of the right products was cited; required fact not stated: SKU-2HVE1UJA.price_inr; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Matching cheapest option(s):
Ironnest SwiftEdge Kashmir Willow Cricket Bat Tennis Ball - Size 6 [SKU-V13VL1QN] — ₹319; stock status: in stock.

**Reference**

Sabse sasta English willow bat Strikeforce PixelFlex (tennis ball, size 6) [SKU-2HVE1UJA] hai, Rs2,989 mein; yeh in stock hai.

**Effective query**

```json
{
  "route": "product",
  "intent": "cheapest",
  "follow_up": false,
  "product_type": "Cricket Bats",
  "sub_category": "Cricket Bats",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-1T8C5HBB: blue colour me hai?

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `answer`; score: 0.9100
- Engine reason: `matching_options`
- Scorer issues: 

**Assistant**

Matching options:
Padvi AstraOne Men's Running Shoes - Blue [SKU-A9A9AXOS] — ₹899; stock status: in stock.
Padvi TidalFusion Men's Running Shoes - Blue [SKU-XXRBKPAR] — ₹1,099; stock status: out of stock.
Trailnest VistaCore Women's Running Shoes - Blue [SKU-YSY3YH6L] — ₹1,399; stock status: in stock.
Stepzo DuneMini Men's Running Shoes - Blue [SKU-EMGTZ8TJ] — ₹2,639; stock status: low stock.
Stepzo AstraZip Women's Running Shoes - Blue [SKU-2NTIZJGC] — ₹2,799; stock status: in stock.
Showing 5 of 7 matching products.

**Reference**

Haan, women’s running shoes mein blue colour ke 3 options hain: Trailnest VistaCore blue [SKU-YSY3YH6L] Rs1,399, Stepzo AstraZip blue [SKU-2NTIZJGC] Rs2,799 aur Kadambh SwiftPlus blue [SKU-T9RPYNQV] Rs4,799. Teeno in stock hain.

**Effective query**

```json
{
  "route": "product",
  "intent": "browse",
  "follow_up": false,
  "product_type": "Running Shoes",
  "sub_category": "Running Shoes",
  "brand": "",
  "product_line": "",
  "constraints": [
    {
      "field": "colour",
      "op": "eq",
      "value": "blue",
      "evidence": "blue"
    }
  ],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-RQHNQJRJ: inme se sabse sasti wali kitne ki hai

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `interpretation_uncertain`
- Scorer issues: no citation: an answer/clarification must cite at least one product ID or policy section; wrong action: expected answer, got clarify

**Assistant**

I couldn't reliably interpret those requirements. Could you rephrase the product, feature or constraint? I haven't established that the catalogue has no match.

**Reference**

Inme sabse sasti blue women’s running shoe Trailnest VistaCore [SKU-YSY3YH6L] hai, Rs1,399 mein.

**Effective query**

```json
null
```

### Q-YQXB0A29: 43 inch smart tv kitne ka hai

- Stage: candidate set/ambiguity
- Expected action: `refuse`; predicted: `clarify`; score: 0.0000
- Engine reason: `requested_values_differ`
- Scorer issues: wrong action: expected refuse, got clarify

**Assistant**

Several variants match. Which one do you mean?
Pavana UltraZip Air Fryer 5.5 L 1500 W - Grey [SKU-0NFJ9RQ1] — ₹6,659; mrp inr: 7399; stock status: in stock; capacity_l: 5.5, colour: grey.
Pavana CometLite Air Fryer 4.2 L 1200 W - Black [SKU-0NWGLTCY] — ₹2,499; mrp inr: 6299; stock status: in stock; capacity_l: 4.2, colour: black.
Voltura BlazeLite Air Fryer 5.5 L 1500 W - Black [SKU-1W3S0YSE] — ₹3,139; mrp inr: 3699; stock status: in stock; capacity_l: 5.5, colour: black.
Kitchora NimbusCore 100 Air Fryer 4.2 L 1200 W - White [SKU-1ZX2A89X] — ₹5,249; mrp inr: 6999; stock status: in stock; capacity_l: 4.2, colour: white.
Voltura CoralEdge 900 Air Fryer 5.5 L 1200 W - White [SKU-2PQ1R9I9] — ₹5,129; mrp inr: 7899; stock status: in stock; capacity_l: 5.5, colour: white.
Showing 5 of 29 matching products.

**Reference**

Sorry, 43 inch smart TV hamare catalogue mein nahi hai - televisions kisi bhi category mein available nahi hain.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "smart tv",
  "sub_category": "Air Fryers",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "price_inr",
    "mrp_inr",
    "stock_status"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-OO16NDEH: IPX7 wala bluetooth speaker hai?

- Stage: candidate set/ambiguity
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `requested_values_differ`
- Scorer issues: wrong action: expected answer, got clarify; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Several variants match. Which one do you mean?
Chargit TerraPlus 40 W Bluetooth Speaker - Beige [SKU-0CJ43IV0] — water resistance rating: IPX7; colour: beige.
Boltek HaloFlex 100 10 W Bluetooth Speaker - Beige [SKU-1DGTBP72] — water resistance rating: not listed; colour: beige.
Zentrix VistaPlus 40 W Bluetooth Speaker - Red [SKU-1QOW1P8R] — water resistance rating: IPX5; colour: red.
Zentrix UltraRun 100 20 W Bluetooth Speaker - Purple [SKU-1W0C2WMB] — water resistance rating: IPX5; colour: purple.
Zentrix PulseTrek 100 10 W Bluetooth Speaker - Red [SKU-2UY0T3NU] — water resistance rating: not listed; colour: red.
Showing 5 of 55 matching products.

**Reference**

IPX7-rated Bluetooth speakers 10 options mein hain, Rs959 se Rs3,739 tak: Chargit TerraPlus 40 W beige [SKU-0CJ43IV0] Rs959 (out of stock), Boltek JetTrek 900 16 W white [SKU-HL72ZEPC] Rs1,019, Sonique LarkMax 5 W blue [SKU-75R51T28] aur navy [SKU-7NC8UVLY] Rs1,049, aur Chargit QuillFlex X1 navy [SKU-Y659GXTG] Rs3,739. Sab IDs list mein hain.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "Bluetooth Speakers",
  "sub_category": "Bluetooth Speakers",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "water_resistance_rating"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-QS00G3B4: 1000 watt wala mixer ka rate

- Stage: intent/candidate set
- Expected action: `clarify`; predicted: `answer`; score: 0.0000
- Engine reason: `unique_or_shared_answer`
- Scorer issues: wrong action: expected clarify, got answer; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Grindora ZephyrBolt 1000 W Mixer Grinder with 3 Jars - Red [SKU-27H9LEZ1] — wattage w: 1000.
Zestro NovaPrime 1000 W Mixer Grinder with 3 Jars - Black [SKU-2Q8NUGDZ] — wattage w: 1000.
Grindora NimbusStep X1 1000 W Mixer Grinder with 3 Jars - Black [SKU-37ZXBZE5] — wattage w: 1000.
Kitchora AstraFit 200 1000 W Mixer Grinder with 2 Jars - Grey [SKU-6YVFZB7P] — wattage w: 1000.
Pavana QuillFit 1000 W Mixer Grinder with 4 Jars - Black [SKU-816OXEA7] — wattage w: 1000.
Showing 5 of 15 matching products.

**Reference**

Several products match: Zestro NovaPrime 1000 W Mixer Grinder with 3 Jars - Black [SKU-2Q8NUGDZ] — ₹1,319 (in stock); Pavana QuillFit 1000 W Mixer Grinder with 4 Jars - Black [SKU-816OXEA7] — ₹3,519 (in stock); Pavana NovaFlex 1000 W Mixer Grinder with 3 Jars - Red [SKU-ZQ85LEU6] — ₹5,309 (out of stock). Which product or variant do you mean?

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "Mixer Grinders",
  "sub_category": "Mixer Grinders",
  "brand": "",
  "product_line": "",
  "constraints": [
    {
      "field": "wattage_w",
      "op": "eq",
      "value": 1000.0,
      "evidence": "1000 watt"
    }
  ],
  "requested_fields": [
    "wattage_w"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-QHOASXQA: paise kab tak wapas aayenge

- Stage: entity/constraint extraction or resolution
- Expected action: `answer`; predicted: `refuse`; score: 0.0000
- Engine reason: `no_matching_product`
- Scorer issues: wrong action: expected answer, got refuse; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

I couldn't find a product matching those requirements in our catalogue.

**Reference**

Refund return pickup ke quality check ke baad initiate hota hai, usually pickup ke 2 business days ke andar. Prepaid order ka paisa original payment method mein aata hai, usually 5-7 business days mein. COD order bank account/UPI ya Saffron store credit mein refund hota hai. (Policy 1.5).

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "unknown",
  "sub_category": "",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": true,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-3A1BK8Z0: 4 jar wala mixer grinder dikhao

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `answer`; score: 0.9400
- Engine reason: `matching_options`
- Scorer issues: 

**Assistant**

Matching options:
Zestro NovaPrime 1000 W Mixer Grinder with 3 Jars - Black [SKU-2Q8NUGDZ] — ₹1,319; stock status: in stock.
Zestro NovaPrime 1000 W Mixer Grinder with 3 Jars - Red [SKU-I1S8JWQC] — ₹1,319; stock status: low stock.
Grindora ZephyrMax 550 W Mixer Grinder with 4 Jars - Grey [SKU-P779FOWD] — ₹1,609; stock status: in stock.
Grindora ZephyrMax 550 W Mixer Grinder with 4 Jars - Blue [SKU-T82BZSRT] — ₹1,609; stock status: in stock.
Pavana JetAir 750 W Mixer Grinder with 4 Jars - Grey [SKU-FZINDT8K] — ₹1,749; stock status: in stock.
Showing 5 of 49 matching products.

**Reference**

4-jar mixer grinders ke 16 options hain, Rs1,609 se Rs4,999 tak: Grindora ZephyrMax grey [SKU-P779FOWD] aur blue [SKU-T82BZSRT] Rs1,609, Pavana JetAir grey [SKU-FZINDT8K] aur black [SKU-PMSO4MA9] Rs1,749, Grindora OrbitGrip 200 red [SKU-JKA4B2N8] Rs2,299, aur Voltura VegaEdge blue [SKU-P4GE28TD] Rs4,999. Kuch options out/low stock hain. Sab IDs list mein hain.

**Effective query**

```json
{
  "route": "product",
  "intent": "browse",
  "follow_up": false,
  "product_type": "Mixer Grinders",
  "sub_category": "Mixer Grinders",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-CSW3VJPS: pavana jetair grey mixer vs grindora orbitgrip 200 red mixer which is cheaper

- Stage: entity/constraint extraction or resolution
- Expected action: `answer`; predicted: `refuse`; score: 0.0000
- Engine reason: `comparison_target_missing`
- Scorer issues: wrong action: expected answer, got refuse; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

I couldn't find every requested product in the catalogue, so I can't make that comparison.

**Reference**

Pavana JetAir 750 W Mixer Grinder with 4 Jars - Grey [SKU-FZINDT8K] — ₹1,749 (in stock); Grindora OrbitGrip 200 750 W Mixer Grinder with 4 Jars - Red [SKU-JKA4B2N8] — ₹2,299 (in stock). Pavana JetAir 750 W Mixer Grinder with 4 Jars - Grey [SKU-FZINDT8K] is cheaper.

**Effective query**

```json
{
  "route": "product",
  "intent": "compare",
  "follow_up": false,
  "product_type": "Mixer Grinders",
  "sub_category": "Mixer Grinders",
  "brand": "Pavana JetAir",
  "product_line": "JetAir",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [
    {
      "brand": "Pavana",
      "product_line": "JetAir",
      "constraints": [
        {
          "field": "colour",
          "op": "in",
          "value": "grey",
          "evidence": "pavana jetair grey"
        }
      ]
    },
    {
      "brand": "Grindora",
      "product_line": "OrbitGrip 200",
      "constraints": [
        {
          "field": "colour",
          "op": "in",
          "value": "red",
          "evidence": "grindora orbitgrip 200 red"
        }
      ]
    }
  ],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-OKUPNJN8: prestige ka pressure cooker 5 litre

- Stage: intent/candidate set
- Expected action: `refuse`; predicted: `clarify`; score: 0.0000
- Engine reason: `interpretation_uncertain`
- Scorer issues: no citation: an answer/clarification must cite at least one product ID or policy section; wrong action: expected refuse, got clarify

**Assistant**

I couldn't reliably interpret those requirements. Could you rephrase the product, feature or constraint? I haven't established that the catalogue has no match.

**Reference**

Sorry, Prestige ka 5 litre pressure cooker hamare catalogue mein nahi hai.

**Effective query**

```json
null
```

### Q-Q5OAUJ4Q: ghar kraft quil edge steel container set price?

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `interpretation_uncertain`
- Scorer issues: no citation: an answer/clarification must cite at least one product ID or policy section; wrong action: expected answer, got clarify

**Assistant**

I couldn't reliably interpret those requirements. Could you rephrase the product, feature or constraint? I haven't established that the catalogue has no match.

**Reference**

Gharkraft QuillEdge stainless steel 12-piece storage container set [SKU-YUQGGEB1] Rs1,709 ka hai aur in stock hai.

**Effective query**

```json
null
```

### Q-D6K9KQMY: laptop wala backpack chahiye

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `answer`; score: 0.9700
- Engine reason: `matching_options`
- Scorer issues: 

**Assistant**

Matching options:
Ghoomo IonMax 35 L Nylon Backpack - Purple [SKU-PYOG0PRT] — ₹279; stock status: in stock.
Jholi BreezePrime 40 L Nylon Backpack - Green [SKU-7F6U1SKH] — ₹399; stock status: out of stock.
Ghoomo IonMax 35 L Nylon Backpack - Red [SKU-21FM8E87] — ₹449; stock status: low stock.
Ghoomo IonMax 35 L Nylon Backpack - Green [SKU-U5K7ZW7L] — ₹449; stock status: low stock.
Packwell RippleEdge 30 L Canvas Backpack - Maroon [SKU-DEZ57XHO] — ₹469; stock status: in stock.
Showing 5 of 100 matching products.

**Reference**

Laptop-compartment backpacks ke 22 options hain, Rs279 se Rs1,199 tak: Ghoomo IonMax 35 L purple [SKU-PYOG0PRT] Rs279, Jholi BreezePrime 40 L green [SKU-7F6U1SKH] Rs399 (out of stock), Ghoomo FluxEdge 40 L beige [SKU-1NHZFBPB] Rs589, Yatrik SageDash black [SKU-BY0OA577] Rs1,049, aur Packwell QuillCore maroon [SKU-CY8JX3BA] Rs1,199. Sab IDs list mein hain.

**Effective query**

```json
{
  "route": "product",
  "intent": "browse",
  "follow_up": false,
  "product_type": "laptop wala backpack",
  "sub_category": "Backpacks",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-FMP5SPB4: 17 inch wala laptop aana chahiye

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `answer`; score: 0.4000
- Engine reason: `matching_options`
- Scorer issues: none of the right products was cited; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Matching options:
Ghoomo IonMax 35 L Nylon Backpack - Purple [SKU-PYOG0PRT] — ₹279; stock status: in stock.
Ghoomo IonMax 35 L Nylon Backpack - Red [SKU-21FM8E87] — ₹449; stock status: low stock.
Ghoomo IonMax 35 L Nylon Backpack - Green [SKU-U5K7ZW7L] — ₹449; stock status: low stock.
Trekora TidalWave 25 L Polyester Backpack - Pink [SKU-EULVOP5Z] — ₹589; stock status: in stock.
Trekora TidalWave 25 L Polyester Backpack - Brown [SKU-KLVJZ9TW] — ₹589; stock status: in stock.
Showing 5 of 15 matching products.

**Reference**

17-inch laptop fit karne wale 7 backpacks hain: Jholi BreezePrime green [SKU-7F6U1SKH] Rs399 (out), Ghoomo FluxEdge 40 L purple [SKU-U2YUVKA2] Rs519 (low stock), beige [SKU-1NHZFBPB] aur tan [SKU-QP4QGX2R] Rs589, navy [SKU-8BT9G7D9] Rs589 (out), Jholi BreezePrime blue [SKU-PW2760LF] Rs599, aur Packwell QuillCore maroon [SKU-CY8JX3BA] Rs1,199.

**Effective query**

```json
{
  "route": "product",
  "intent": "browse",
  "follow_up": true,
  "product_type": "laptop wala backpack",
  "sub_category": "Backpacks",
  "brand": "",
  "product_line": "",
  "constraints": [
    {
      "field": "fits_laptop_upto_in",
      "op": "lt",
      "value": 17.0,
      "evidence": "17 inch wala laptop"
    }
  ],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "refine_search",
  "remove_constraints": []
}
```

### Q-OCQIPLXY: ghoomo wala kitne ka hai

- Stage: intent/candidate set
- Expected action: `clarify`; predicted: `answer`; score: 0.0000
- Engine reason: `matching_options`
- Scorer issues: wrong action: expected clarify, got answer; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Matching options:
Ghoomo IonMax 35 L Nylon Backpack - Purple [SKU-PYOG0PRT] — ₹279; stock status: in stock.
Ghoomo IonMax 35 L Nylon Backpack - Red [SKU-21FM8E87] — ₹449; stock status: low stock.
Ghoomo IonMax 35 L Nylon Backpack - Green [SKU-U5K7ZW7L] — ₹449; stock status: low stock.
Ghoomo CometMax 30 L Canvas Backpack - Blue [SKU-ON45FADI] — ₹1,099; stock status: out of stock.

**Reference**

17-inch Ghoomo backpack 4 colours mein hai: Purple [SKU-U2YUVKA2] Rs519 (low stock), Beige [SKU-1NHZFBPB] aur Tan [SKU-QP4QGX2R] Rs589 (in stock), aur Navy [SKU-8BT9G7D9] Rs589 (out of stock). Kaunsa colour chahiye?

**Effective query**

```json
{
  "route": "product",
  "intent": "browse",
  "follow_up": true,
  "product_type": "laptop wala backpack",
  "sub_category": "Backpacks",
  "brand": "Ghoomo",
  "product_line": "",
  "constraints": [
    {
      "field": "fits_laptop_upto_in",
      "op": "lt",
      "value": 17.0,
      "evidence": "17 inch wala laptop"
    }
  ],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "refine_search",
  "remove_constraints": []
}
```

### Q-VVGR30B0: dubai me deliver karte ho?

- Stage: policy section selection/routing
- Expected action: `answer`; predicted: `refuse`; score: 0.0000
- Engine reason: `policy_gap`
- Scorer issues: wrong action: expected answer, got refuse; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

The supplied store policy does not specify that, so I can't confirm it.

**Reference**

Nahi, hum sirf India ke serviceable PIN codes par deliver karte hain. Policy 2.3 ke according international shipping, including Dubai, available nahi hai.

**Effective query**

```json
{
  "route": "policy",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "",
  "sub_category": "",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-U0ZG8U38: cabin size trolley bag ka price

- Stage: candidate set/ambiguity
- Expected action: `clarify`; predicted: `clarify`; score: 0.9100
- Engine reason: `requested_values_differ`
- Scorer issues: 

**Assistant**

Several variants match. Which one do you mean?
Trekora NimbusWave Hard Shell Cabin Trolley Bag - Tan [SKU-01K822WP] — ₹1,859; stock status: in stock; material: polyester, colour: tan.
Ghoomo BreezeCore Hard Shell Large Trolley Bag - Brown [SKU-0OXUON6I] — ₹2,719; stock status: in stock; material: polycarbonate, colour: brown.
Ghoomo KiteMax Hard Shell Medium Trolley Bag - Purple [SKU-0UNOM2P9] — ₹3,349; stock status: in stock; material: polyester, colour: purple.
Yatrik KiteDash Soft Shell Cabin Trolley Bag - Blue [SKU-23X71A5S] — ₹2,099; stock status: in stock; material: polycarbonate, colour: blue.
Trekora CometFusion Hard Shell Large Trolley Bag - Maroon [SKU-2A1F06SR] — ₹5,949; stock status: in stock; material: polyester, colour: maroon.
Showing 5 of 71 matching products.

**Reference**

Cabin-size trolley bags 26 options mein hain, Rs1,039 se Rs8,399 tak, soft aur hard shell dono: Jholi TerraZip soft navy [SKU-JG9ZUTZS] Rs1,039, Ghoomo BreezeCore hard brown [SKU-W7V6UM60] Rs1,759, Trekora NimbusWave hard tan [SKU-01K822WP] Rs1,859, aur Trekora ZephyrLoop soft grey [SKU-TZSPAXVJ] Rs8,399. Kaunsa shell/budget chahiye?

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "cabin size",
  "sub_category": "Trolley Bags",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-Z739P7NK: Sootli DuneTrek 26 cm kadai induction pe chalegi?

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `answer`; score: 0.9500
- Engine reason: `unique_or_shared_answer`
- Scorer issues: 

**Assistant**

Sootli DuneTrek Hard Anodised Aluminium Kadai 28 cm [SKU-EC2QRFEL] — induction compatible: no.
Sootli DuneTrek Hard Anodised Aluminium Kadai 26 cm [SKU-I09A3NWE] — induction compatible: no.
Sootli DuneTrek Hard Anodised Aluminium Kadai 24 cm [SKU-PWX44MMK] — induction compatible: no.

**Reference**

Nahi, Sootli DuneTrek 26 cm hard-anodised aluminium kadai [SKU-I09A3NWE] induction par nahi chalegi - catalogue mein induction_compatible=false hai.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "Kadai & Woks",
  "sub_category": "Kadai & Woks",
  "brand": "Sootli",
  "product_line": "DuneTrek",
  "constraints": [],
  "requested_fields": [
    "induction_compatible"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-DLA5NOTA: cotton kurta under 1500 hai kya

- Stage: candidate set/ambiguity
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `requested_values_differ`
- Scorer issues: wrong action: expected answer, got clarify; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Several variants match. Which one do you mean?
Urbanloom SageRun Men's Cotton Embroidered Kurta - Blue [SKU-1TUVNGU8] — ₹1,099; stock status: out of stock; gender: men, material: cotton, sizes: S, M, L, XL, XXL, colour: blue.
Threadcraft MiraPrime Men's Cotton Printed Kurta - Brown [SKU-49BFA3IL] — ₹649; stock status: low stock; gender: men, material: cotton, sizes: S, M, L, XL, XXL, colour: brown.
Northline CoralFusion Men's Cotton Solid Kurta - Mustard [SKU-4UJTZ64A] — ₹259; stock status: in stock; gender: men, material: cotton, sizes: S, M, L, XL, XXL, colour: mustard.
Threadcraft Aangan Plus Men's Cotton Printed Kurta - Maroon [SKU-5UVPMZKL] — ₹579; stock status: low stock; gender: men, material: cotton, sizes: S, M, L, XL, XXL, colour: maroon.
Urbanloom PulsePrime Men's Cotton Solid Kurta - Mustard [SKU-65EEXYEG] — ₹389; stock status: in stock; gender: men, material: cotton, sizes: S, M, L, XL, XXL, colour: mustard.
Showing 5 of 15 matching products.

**Reference**

Haan, Rs1,500 ke andar 15 cotton kurtas hain, Rs259 se Rs1,199 tak: Northline CoralFusion mustard [SKU-4UJTZ64A] Rs259, pink [SKU-SY566YNK] Rs319, Urbanloom PulsePrime mustard [SKU-65EEXYEG] Rs389, Threadcraft Aangan Plus green [SKU-T5I969EP] Rs549, aur Kesariya Ira lavender [SKU-W1KOQ1V8] Rs1,199. Kuch options out of stock hain. Sab IDs list mein hain.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "Kurtas",
  "sub_category": "Kurtas",
  "brand": "",
  "product_line": "",
  "constraints": [
    {
      "field": "material",
      "op": "eq",
      "value": "cotton",
      "evidence": "cotton"
    },
    {
      "field": "price_inr",
      "op": "lt",
      "value": 1500.0,
      "evidence": "under 1500"
    }
  ],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-RZ35EPND: 1.5 litre kettle sabse sasti kaunsi hai

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `interpretation_uncertain`
- Scorer issues: no citation: an answer/clarification must cite at least one product ID or policy section; wrong action: expected answer, got clarify

**Assistant**

I couldn't reliably interpret those requirements. Could you rephrase the product, feature or constraint? I haven't established that the catalogue has no match.

**Reference**

Sabse sasti 1.5 litre kettle Voltura ZenFit 700 stainless steel white [SKU-8AFUZQU0] hai, Rs449 mein; yeh in stock hai.

**Effective query**

```json
null
```

### Q-B2IWLQZQ: Rasoiya PulsePlus 24 cm kadai induction compatible hai?

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `answer`; score: 0.9625
- Engine reason: `unique_or_shared_answer`
- Scorer issues: 

**Assistant**

Rasoiya PulsePlus Triply Stainless Steel Kadai 26 cm [SKU-CGX7NBXO] — induction compatible: yes.
Rasoiya PulsePlus Triply Stainless Steel Kadai 24 cm [SKU-V0DTSBYK] — induction compatible: yes.

**Reference**

Haan, Rasoiya PulsePlus 24 cm triply stainless steel kadai [SKU-V0DTSBYK] induction compatible hai; yeh dishwasher safe bhi hai. Price Rs449, in stock.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "Kadai & Woks",
  "sub_category": "Kadai & Woks",
  "brand": "Rasoiya",
  "product_line": "PulsePlus",
  "constraints": [],
  "requested_fields": [
    "induction_compatible"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-GJMQAF2A: sale me liya tha return hoga?

- Stage: policy section selection/routing
- Expected action: `answer`; predicted: `answer`; score: 0.4000
- Engine reason: `policy_quoted_verbatim`
- Scorer issues: policy credit 0.00 (needed ['7.5']); no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Most products can be returned within **30 days of delivery**. The 30 days are counted from the delivery date shown in your order details. Exceptions are listed in Section 6. [Policy 1.1]

Returns are **free**. We arrange a doorstep pickup at no cost and we do **not** charge any restocking fee. You do not need to ship the item back yourself. [Policy 1.2]

The refund is initiated after the returned item passes a quality check, usually within 2 business days of pickup. Prepaid orders are refunded to the original payment method; the money usually reflects within 5–7 business days. Cash on Delivery (COD) orders are refunded to a bank account or UPI ID that you provide, or as Saffron store credit if you prefer. [Policy 1.5]

**Reference**

Sale/discount mein liya gaya item bhi normal return policy ke under aata hai. Policy 7.5 ke according discounted ya sale items par Section 1 wali return policy aur Section 3 wali warranty full-price items jaisi hi lagti hai.

**Effective query**

```json
{
  "route": "policy",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "",
  "sub_category": "",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-QESX84E6: neem face wash kitne ka hai

- Stage: candidate set/ambiguity
- Expected action: `clarify`; predicted: `clarify`; score: 0.4000
- Engine reason: `requested_values_differ`
- Scorer issues: clarification cited 0 of the matching products (need >= 2); no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Several variants match. Which one do you mean?
Mistique NimbusWave Aloe Vera Face Wash 100 ml [SKU-0TN97WOA] — ₹629; stock status: in stock; gender: women, volume_ml: 100.
Herbique KiteWave Turmeric Face Wash 150 ml [SKU-0ZT2F6F7] — ₹779; stock status: in stock; gender: unisex, volume_ml: 150.
Silkara MiraEdge Turmeric Face Wash 50 ml [SKU-1G6M4CVV] — ₹259; stock status: in stock; gender: unisex, volume_ml: 50.
Glowveda TidalLite Salicylic Acid Face Wash 50 ml [SKU-2T695EP7] — ₹499; stock status: in stock; gender: women, volume_ml: 50.
Silkara VistaEdge Activated Charcoal Face Wash 150 ml [SKU-3A2RJY17] — ₹419; stock status: in stock; gender: women, volume_ml: 150.
Showing 5 of 86 matching products.

**Reference**

Neem face wash 11 options mein hain, Rs99 se Rs749 tak aur 50-150 ml sizes: Groomex NimbusSoft 50 ml [SKU-PUCUEJ0B] Rs99 (out of stock) aur 100 ml [SKU-E3JWKDU1] Rs159, Silkara BlazePro 50 ml [SKU-6FI4G75N] Rs279, Glowveda JetBolt 150 ml [SKU-FIRT9MMF] Rs499, aur Glowveda DuneGrip 150 ml [SKU-JP2HK98W] Rs749. Kaunsa brand/size chahiye?

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "kit",
  "sub_category": "Face Wash",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-RQGDGOTG: padvi astra one blue ya stepzo dune mini blue running shoe, kaunsa sasta hai?

- Stage: candidate set/ambiguity
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `comparison_target_ambiguous`
- Scorer issues: wrong action: expected answer, got clarify; no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Which variant do you mean for the comparison?
Stepzo DuneMini Men's Running Shoes - Teal [SKU-26A20YCR] — ₹2,639; stock status: in stock; gender: men, sizes: UK 6, UK 7, UK 8, UK 9, UK 10, colour: teal.
Stepzo DuneMini Men's Running Shoes - Navy [SKU-B79MXSWD] — ₹2,799; stock status: in stock; gender: men, sizes: UK 6, UK 7, UK 8, UK 9, UK 10, colour: navy.
Stepzo DuneMini Men's Running Shoes - Purple [SKU-D24QG2OI] — ₹2,639; stock status: in stock; gender: men, sizes: UK 6, UK 7, UK 8, UK 9, UK 10, colour: purple.
Stepzo DuneMini Men's Running Shoes - Blue [SKU-EMGTZ8TJ] — ₹2,639; stock status: low stock; gender: men, sizes: UK 6, UK 7, UK 8, UK 9, UK 10, colour: blue.

**Reference**

Padvi AstraOne Men's Running Shoes - Blue [SKU-A9A9AXOS] — ₹899 (in stock); Stepzo DuneMini Men's Running Shoes - Blue [SKU-EMGTZ8TJ] — ₹2,639 (low stock). Padvi AstraOne Men's Running Shoes - Blue [SKU-A9A9AXOS] is cheaper.

**Effective query**

```json
{
  "route": "product",
  "intent": "compare",
  "follow_up": false,
  "product_type": "Running Shoes",
  "sub_category": "Running Shoes",
  "brand": "Padvi",
  "product_line": "AstraOne",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [
    {
      "brand": "Stepzo",
      "product_line": "DuneMini",
      "constraints": []
    }
  ],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-U74FYCE9: teddy bear kitne ka hai

- Stage: candidate set/ambiguity
- Expected action: `clarify`; predicted: `clarify`; score: 0.4000
- Engine reason: `requested_values_differ`
- Scorer issues: clarification cited 1 of the matching products (need >= 2); no relevant citation (none of the cited products/sections is what the question needed): no grounded credit

**Assistant**

Several variants match. Which one do you mean?
Champu EchoEdge Elephant Soft Toy 60 cm [SKU-1M8AD3AH] — ₹839; stock status: out of stock; material: plush polyester, colour: pink.
Tinkorra BlazeAir Unicorn Soft Toy 25 cm [SKU-20RS7G87] — ₹379; stock status: out of stock; material: plush polyester, colour: grey.
Brickie UrbanSoft Monkey Soft Toy 25 cm [SKU-2RK1H2MU] — ₹719; stock status: in stock; material: plush polyester, colour: brown.
Champu TerraFlex Unicorn Soft Toy 25 cm [SKU-2RPRL7XP] — ₹599; stock status: in stock; material: plush polyester, colour: pink.
Tinkorra PulseNeo Teddy Bear Soft Toy 60 cm [SKU-3I22G1BU] — ₹2,729; stock status: in stock; material: plush polyester, colour: brown.
Showing 5 of 61 matching products.

**Reference**

Teddy bears 7 options mein hain, Rs849 se Rs2,729 tak aur 25/30/45/60 cm sizes: Tinkorra HaloMini 25 cm blue [SKU-QPLFTHQP] Rs849, HaloMini 30 cm [SKU-T7XKD2PO] Rs999, Khilona TerraPlus 45 cm grey [SKU-IEK0UZM0] Rs1,189 (low stock), aur PulseNeo 60 cm brown [SKU-3I22G1BU] Rs2,729. Kaunsa size chahiye?

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "teddy bear",
  "sub_category": "Soft Toys",
  "brand": "",
  "product_line": "",
  "constraints": [],
  "requested_fields": [
    "price_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```

### Q-PQ0GVJFN: 1500 ke andar wale?

- Stage: intent/candidate set
- Expected action: `answer`; predicted: `clarify`; score: 0.0000
- Engine reason: `interpretation_uncertain`
- Scorer issues: no citation: an answer/clarification must cite at least one product ID or policy section; wrong action: expected answer, got clarify

**Assistant**

I couldn't reliably interpret those requirements. Could you rephrase the product, feature or constraint? I haven't established that the catalogue has no match.

**Reference**

Rs1,500 ke andar 16 men’s linen kurtas hain, Rs259 se Rs1,299 tak: Threadcraft Bandhej Classic orange [SKU-6P78LEGP] Rs259 (low stock), Saanjh Aangan maroon [SKU-KM3BOD7H] Rs509, Saanjh GlidePlus red [SKU-3PANL1IM] Rs619, Northline Shagun yellow [SKU-CNGV9VG4] Rs699, aur Tanvika Tara Plus white [SKU-I4E6G8LJ] Rs1,299. Sab IDs list mein hain.

**Effective query**

```json
null
```

### Q-G3SQO6UW: rasoiya flux plus steel dabba set pe kitna discount hai

- Stage: requested-field extraction/completeness
- Expected action: `answer`; predicted: `answer`; score: 0.9000
- Engine reason: `unique_or_shared_answer`
- Scorer issues: required fact not stated: SKU-4W2Z2JDU.price_inr

**Assistant**

Rasoiya FluxPlus Stainless Steel Storage Container Set of 12 [SKU-4W2Z2JDU] — discount inr: 600.

**Reference**

Rasoiya FluxPlus 12-piece stainless steel container set [SKU-4W2Z2JDU] par Rs600 ka discount hai: MRP Rs999, selling price Rs399.

**Effective query**

```json
{
  "route": "product",
  "intent": "lookup",
  "follow_up": false,
  "product_type": "steel dabba set",
  "sub_category": "Storage Containers",
  "brand": "Rasoiya",
  "product_line": "FluxPlus",
  "constraints": [
    {
      "field": "material",
      "op": "eq",
      "value": "stainless steel",
      "evidence": "steel"
    }
  ],
  "requested_fields": [
    "discount_inr"
  ],
  "targets": [],
  "unsupported_product": false,
  "operation": "new_search",
  "remove_constraints": []
}
```
