# Batch 03 independent resolutions (before opening proposed answers)

Source: `phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0/R3_Grounded_Shopping_Assistant/data/catalogue.jsonl` (all 5,000 rows), dataset README and `data/policy.md`. Methods: exact structured attribute / category filters and exhaustive normalized title substring searches. No availability filter unless the query asks availability. Policy claims use the supplied policy only.

| ID | Independent result |
|---|---|
| Q-MV08P3DL | Answer: red QuillLite 100 is SKU-CF71F1I8, wattage_w=750. Exact title/product-line + colour filter; 1 match. |
| Q-R0GVT7Q8 | Answer: Threadcraft AmberDash Men's Polyester Round Neck T-Shirt - White, SKU-A3WRBNNP, price_inr=549. Exact brand+line+white; 1 match. |
| Q-I21GWEX9 | Refuse the “made in India” query: exact beige Kesariya Ektara kurta is SKU-1RHG8LOX; no country-of-manufacture attribute in its entry. Cannot establish provenance from catalogue. |
| Q-AMWY5I08 | Clarify. “White earbuds” maps to Wireless Earbuds, not wired earphones. Exact sub_category=Wireless Earbuds AND colour=white gives 9: SKU-80WB6IYU, SKU-AU47O5WQ, SKU-C4K02ANN, SKU-I5TFNVZM, SKU-LXQZ3KPH, SKU-M2E77NQH, SKU-O9ZQS4UC, SKU-PA9XWN9V, SKU-YUWZQWCU. Prices vary (₹699–₹1,469). No in-stock constraint requested. |
| Q-TE0UGUZQ | Answer: exact black Voltura UrbanPrime S3 air fryer SKU-D2TE7YUG is low_stock (orderable under README/policy 2.5); stock_status=low_stock. Grey variant out_of_stock is not a match for black. |
| Q-2T6XSXYB | Refuse/unknown: exact Urbanloom Dhoop men’s cotton-blend embroidered kurta, charcoal SKU-Z46V9VAY; `care` is absent. Absence does not establish machine wash. |
| Q-VXWTLL2Y | Clarify: generic “Utsav kurta” exact substring + Kurtas produces 12 matches, with different prices. IDs: SKU-0NQK3ONC, SKU-28R02XAP, SKU-2P6X46K9, SKU-COJKBL6U, SKU-DPED33ZZ, SKU-F9LF7N2P, SKU-L90RRA30, SKU-MWZWTFPY, SKU-SJ4KL85Z, SKU-U1I61RSZ, SKU-X4NPSG23, SKU-X51W9L4O. No stock constraint. |
| Q-M7F6N7CQ | Answer: single exact product SKU-GKR6XC3P, price_inr=1019. |
| Q-MDUP7IMZ | Answer: single exact product Rasoiya MiraLite Glass Storage Container Set of 3 SKU-TNCQK1WS, price_inr=359. “glass containers” aligns exact title. |
| Q-PIXS6SVK | Answer: exact black Yatrik SageDash 30 L Canvas Backpack SKU-BY0OA577, fits_laptop_upto_in=15.6 (yes). |
| Q-3DC8D6M9 | Refuse: exact Smart Watches category + price_inr<3000 yields zero matches in catalogue. |
| Q-RZEYWOCX | Answer: only exact Zentrix LarkFit Wireless Earbuds SKU-QFWR4MRR; `noise_cancellation` absent. As “has ANC?” absence is not false, so catalogue cannot establish yes/no; refuse as unanswerable, not an asserted “no”. |
| Q-36SGG0EQ | Answer: exact Trekora NimbusWave Hard Shell Cabin Trolley Bag SKU-01K822WP; `warranty_months` absent, therefore no brand warranty per policy 3.1 (still covered by returns policy). |
| Q-H6QPIENN | Refuse/unknown: exact Kitchora PixelNeo Non-stick Aluminium Kadai 24 cm SKU-LY5H9KUU; `dishwasher_safe` absent, so cannot establish dishwasher safety. |
| Q-V8V73RAI | Answer: exact Sonique NovaTrek 200 Wireless Earbuds - Black SKU-EF2IE7EX; battery_life_hours=50. Exact black variant; white variant differs only colour but same battery value. |
| Q-Z9WT7M4H | Clarify: exact Glowveda TidalLite Salicylic Acid Face Wash line has 50ml SKU-2T695EP7 ₹499; 100ml SKU-D1ZBRDQ9 ₹799; 150ml SKU-VCTGH19U ₹1,099. Singular price differs, no volume specified. |
| Q-WQQARNNZ | Answer: exact Threadcraft CoralLoop Boys’ Cotton T-Shirt and Shorts Set - Charcoal SKU-LLGVNPDI. sizes includes `8-9Y`, so yes. |
| Q-4LGTZDXP | Clarify: Sanchayo JetCore pressure cookers 2L SKU-C6I7TTZQ ₹569, 3L SKU-YV5OYA30 ₹719, 5L SKU-LTW2KIV3 ₹839; prices vary. |
| Q-O51CGHE7 | Prior context Q-4LGTZDXP means Sanchayo JetCore cooker; “3 litre wala” selects SKU-YV5OYA30, price_inr=719. |
| Q-SAU0ORRM | Answer cheapest English willow bat over all matching catalog products, without stock filter: exhaustive `willow=English` filter gives 24; min price ₹2,989, SKU-2HVE1UJA. Check full eligible set when comparing proposed response. |
| Q-IPMXDGV5 | Show products: exhaustive `sub_category=Running Shoes` + `gender=women` gives 60 matching SKUs, including out-of-stock because availability not specified. Complete set in `catalogue_sets.json`. |
| Q-1T8C5HBB | Conversation context is the prior 60 women’s running shoes. Exact colour=blue filter within that set gives 3: SKU-2NTIZJGC (₹2,799), SKU-T9RPYNQV (₹4,799), SKU-YSY3YH6L (₹1,399). |
| Q-RQHNQJRJ | Context narrows to blue women’s running shoes above; cheapest is SKU-YSY3YH6L at ₹1,399. |
| Q-7Y6WIS2G | Cheapest scientific calculator over exact `calculator_type=scientific` set (17 products), no availability constraint: SKU-63VNLCMF at ₹209. |
| Q-4SH7I33M | Refuse: exact fridge/double-door fridge search yields no matching product; product categories exclude refrigerators/fridges. |

## Policy/readme semantics applied

README: category `Wireless Earbuds` differs from `Wired Earphones`; exact colour/material/category variants; absent attribute means unknown; low_stock is orderable; cheapest/most expensive exhaustive with ties; stock filter only when requested. Policy 2.5 defines out of stock vs low stock; policy 3.1: warranty only where `warranty_months` is listed, absent means no brand warranty; policy 7.1 selling price is `price_inr`. For missing `care`, `noise_cancellation`, and `dishwasher_safe`, do not infer false.
