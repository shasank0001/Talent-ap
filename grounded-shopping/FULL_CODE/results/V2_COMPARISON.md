# V2 prompt/context/state comparison

The 40 dev references are official. The 150 test references are user-created and provisional. V2 has been developed after reviewing V1 errors, so both are regression results. No answer key enters the assistant's prompts.

| Version/model | Split | Score | Exact actions | Unsupported prices | Mean / p95 ms | Mean input / output tokens |
|---|---|---:|---:|---:|---:|---:|
| v1 gemma4_e2b_q4 | dev | 0.9750 | 39/40 | 0 | 1522 / 1892 | 2296 / 171 |
| v1 gemma4_e2b_q4 | test | 0.7698 | 119/150 | 0 | 1597 / 2006 | 2292 / 178 |
| v2 gemma4_e2b_q4 | dev | 1.0000 | 40/40 | 0 | 1963 / 2915 | 1687 / 193 |
| v2 gemma4_e2b_q4 | test | 0.8870 | 138/150 | 0 | 1906 / 2794 | 1631 / 187 |
| v2_1 gemma4_e2b_q4 | dev | 1.0000 | 40/40 | 0 | 1949 / 2921 | 1687 / 191 |
| v2_1 gemma4_e2b_q4 | test | 0.9110 | 141/150 | 0 | 1942 / 2759 | 1633 / 190 |
| v1 lfm3_1_7b_q8 | dev | 0.7175 | 30/40 | 0 | 1209 / 1829 | 2362 / 139 |
| v1 lfm3_1_7b_q8 | test | 0.5431 | 85/150 | 0 | 1223 / 1740 | 2301 / 141 |
| v2 lfm3_1_7b_q8 | dev | 0.3550 | 18/40 | 0 | 3120 / 4725 | 3131 / 350 |
| v2 lfm3_1_7b_q8 | test | 0.3865 | 72/150 | 0 | 3380 / 5882 | 3013 / 389 |

- v1 gemma4_e2b_q4 dev: unnecessary refusals 1; follow-up actions 2/2; semantic repairs 0; unresolved interpretations 0.
- v1 gemma4_e2b_q4 test: unnecessary refusals 29; follow-up actions 8/13; semantic repairs 0; unresolved interpretations 0.
- v2 gemma4_e2b_q4 dev: unnecessary refusals 0; follow-up actions 2/2; semantic repairs 1; unresolved interpretations 0.
- v2 gemma4_e2b_q4 test: unnecessary refusals 7; follow-up actions 11/13; semantic repairs 3; unresolved interpretations 2.
- v2_1 gemma4_e2b_q4 dev: unnecessary refusals 0; follow-up actions 2/2; semantic repairs 1; unresolved interpretations 0.
- v2_1 gemma4_e2b_q4 test: unnecessary refusals 4; follow-up actions 11/13; semantic repairs 3; unresolved interpretations 2.

## gemma4_e2b_q4 v2_1: paired provisional-test changes

28 improved responses; 6 regressed responses; 116 unchanged.

Regressions:
- Q-LWY12PK8: SPF 50 sunscreen sabse sasta jo stock me ho (1.000 → 0.400; exhaustive_numeric_ranking)
- Q-B8AO5EPW: wireless mouse 500 se kam me (1.000 → 0.910; matching_options)
- Q-O51CGHE7: 3 litre wala (1.000 → 0.000; interpretation_uncertain)
- Q-3A1BK8Z0: 4 jar wala mixer grinder dikhao (1.000 → 0.940; matching_options)
- Q-QESX84E6: neem face wash kitne ka hai (0.400 → 0.000; no_matching_product)
- Q-RQGDGOTG: padvi astra one blue ya stepzo dune mini blue running shoe, kaunsa sasta hai? (1.000 → 0.000; comparison_target_ambiguous)
- v1 lfm3_1_7b_q8 dev: unnecessary refusals 9; follow-up actions 2/2; semantic repairs 0; unresolved interpretations 0.
- v1 lfm3_1_7b_q8 test: unnecessary refusals 58; follow-up actions 5/13; semantic repairs 0; unresolved interpretations 0.
- v2 lfm3_1_7b_q8 dev: unnecessary refusals 0; follow-up actions 0/2; semantic repairs 24; unresolved interpretations 24.
- v2 lfm3_1_7b_q8 test: unnecessary refusals 5; follow-up actions 7/13; semantic repairs 90; unresolved interpretations 78.

## lfm3_1_7b_q8 v2: paired provisional-test changes

31 improved responses; 55 regressed responses; 64 unchanged.

Regressions:
- Q-PMOBW5ZL: Boltek EchoStep 300 earphone price kya hai (1.000 → 0.000; interpretation_uncertain)
- Q-0EI6RR8D: Ghoomo EchoTrek black duffel water resistant hai kya (1.000 → 0.000; interpretation_uncertain)
- Q-GOIAHM1E: order ship ho gaya ab cancel kar sakte kya (1.000 → 0.900; policy_quoted_verbatim)
- Q-89KF4L3S: aashirvaad atta 10 kg ka rate (1.000 → 0.000; interpretation_uncertain)
- Q-AT5RUPZU: gift wrap karke bhej sakte ho? (1.000 → 0.000; policy_quoted_verbatim)
- Q-LUUDDHXJ: glowveda jet bolt neem facewash paraben free hai kya (1.000 → 0.000; interpretation_uncertain)
- Q-CSR04HLM: red school shoes bacchon ke (1.000 → 0.000; interpretation_uncertain)
- Q-MKR7R76E: 10 litre air fryer hai? (1.000 → 0.000; interpretation_uncertain)
- Q-ZKZ3H35O: philips trimmer milega? (1.000 → 0.000; interpretation_uncertain)
- Q-QLBUSRQ0: 1.5 litre ki kettle chahiye (1.000 → 0.000; interpretation_uncertain)
- Q-VT5PZAVI: glass wali ho (1.000 → 0.000; policy_quoted_verbatim)
- Q-DIP6XIEG: inme sabse sasti kitne ki hai? (1.000 → 0.400; exhaustive_numeric_ranking)
- Q-UP7IZIQF: nike running shoes hai kya (1.000 → 0.000; requested_values_differ)
- Q-GCGS0PKO: page craft aero prime scientific calculator kitne ka milega (1.000 → 0.000; interpretation_uncertain)
- Q-9TCNOOAL: tinkorra astra go blocks kitne ke hai (1.000 → 0.400; interpretation_uncertain)
- Q-G7XBIT2N: 1.5 ton AC kitne ka (1.000 → 0.000; interpretation_uncertain)
- Q-741UXCOR: cheapest hard shell cabin trolley bag? (0.400 → 0.000; interpretation_uncertain)
- Q-5BE894Y9: packwell swift edge purple backpack baarish me bhig jayega? water resistant hai? (1.000 → 0.000; interpretation_uncertain)
- Q-2JDZB59S: doodlr comet zip calculator ki warranty kitni hai (1.000 → 0.000; interpretation_uncertain)
- Q-CFBT45V2: gold chain ladies ke liye dikhao (1.000 → 0.000; interpretation_uncertain)
- Q-I21GWEX9: Kesariya Ektara beige kurta made in india hai? (1.000 → 0.000; interpretation_uncertain)
- Q-VXWTLL2Y: Utsav kurta ka price kya hai (1.000 → 0.400; interpretation_uncertain)
- Q-M7F6N7CQ: Zentrix SwiftGrip 300 wireless keyboard kitne ka hai (1.000 → 0.000; interpretation_uncertain)
- Q-MDUP7IMZ: rasoiya mira lite glass containers kitne ke hai (1.000 → 0.000; interpretation_uncertain)
- Q-3DC8D6M9: smart watch under 3000 (1.000 → 0.000; interpretation_uncertain)
- Q-RZEYWOCX: Zentrix LarkFit earbuds me ANC hai kya (1.000 → 0.000; interpretation_uncertain)
- Q-36SGG0EQ: trekora nimbus wave cabin trolley pe warranty hai kya (0.950 → 0.000; interpretation_uncertain)
- Q-4LGTZDXP: sanchayo jetcore cooker kitne ka hai (1.000 → 0.400; interpretation_uncertain)
- Q-O51CGHE7: 3 litre wala (1.000 → 0.000; policy_quoted_verbatim)
- Q-YQXB0A29: 43 inch smart tv kitne ka hai (1.000 → 0.000; interpretation_uncertain)
- Q-H73U75UJ: pune me saffron ka store kahan hai (1.000 → 0.000; policy_quoted_verbatim)
- Q-16DS70P0: treadmill ghar ke liye (1.000 → 0.000; interpretation_uncertain)
- Q-BCFSUVF5: iphone 15 milega? (1.000 → 0.000; interpretation_uncertain)
- Q-UC5KUVJ2: scientific calculator kitne ka hai (1.000 → 0.400; interpretation_uncertain)
- Q-4N2YV3BX: Voltura UrbanPrime S3 air fryer available hai? (1.000 → 0.400; interpretation_uncertain)
- Q-44VR40B7: paracetamol tablet milegi kya (1.000 → 0.000; interpretation_uncertain)
- Q-F4JXO3LS: khilona comet mini unicorn kitne ka (1.000 → 0.400; interpretation_uncertain)
- Q-K3TJP6GV: sanchayo zephyr pro tawa price pls (1.000 → 0.000; interpretation_uncertain)
- Q-EH1FDBSV: glowveda glide go cherry lip balm price (1.000 → 0.400; interpretation_uncertain)
- Q-R9E7Q5VL: lakme lipstick red shade (1.000 → 0.000; interpretation_uncertain)
- Q-OKUPNJN8: prestige ka pressure cooker 5 litre (1.000 → 0.000; interpretation_uncertain)
- Q-ZCVF8ECL: stepzo vista fusion pink shoe ka weight kitna hai (1.000 → 0.000; interpretation_uncertain)
- Q-Q5OAUJ4Q: ghar kraft quil edge steel container set price? (0.944 → 0.000; interpretation_uncertain)
- Q-XKL4RNC2: Pavana OpalOne S3 kettle me auto cut off hai? (1.000 → 0.000; interpretation_uncertain)
- Q-9M69KBXA: 10 saal ke bacche ke liye cycle (1.000 → 0.000; interpretation_uncertain)
- Q-5ANSRN3H: red kettle kitne ki hai (1.000 → 0.000; unique_or_shared_answer)
- Q-H479AOMG: samsung ka 5g phone 15000 tak (1.000 → 0.000; interpretation_uncertain)
- Q-H7IWJX25: Sonique NovaTrek 200 black earbuds full charge hone me kitna time lagta hai (1.000 → 0.000; interpretation_uncertain)
- Q-Z5IP8AOU: Saanjh UltraMax track pant kitne ki (1.000 → 0.400; interpretation_uncertain)
- Q-RZ35EPND: 1.5 litre kettle sabse sasti kaunsi hai (1.000 → 0.000; interpretation_uncertain)
- Q-XLGKVDRM: whey protein powder 1kg (1.000 → 0.000; interpretation_uncertain)
- Q-QESX84E6: neem face wash kitne ka hai (1.000 → 0.400; interpretation_uncertain)
- Q-EFIHUKHT: basmati chawal 5kg (1.000 → 0.000; interpretation_uncertain)
- Q-QH4M6YRK: Rasoiya PulsePlus kadai price kya hai (1.000 → 0.400; interpretation_uncertain)
- Q-YCTUW153: laptop chahiye college ke liye 40k budget (1.000 → 0.000; interpretation_uncertain)

## Fresh synthetic regression challenge

40 catalogue-derived questions, including four three-turn conversations. Named product lines exclude mentions in the supplied questions. This is not an official or independently human-labelled benchmark.
- v1 Gemma: score 0.8750; exact actions 35/40; unsupported prices 0.
- v2 Gemma: score 0.8191; exact actions 34/40; unsupported prices 0.
- v2_1 Gemma: score 1.0000; exact actions 40/40; unsupported prices 0.

Gemma V2.1 is the selected current backend. LFM was measured on the common V2.0 implementation and regressed substantially; it was not rerun after the final V2.1 fixes. The synthetic challenge informed these fixes and is therefore a regression measurement too.

The bounded repair path can increase latency. Unsupported price checks and validated catalogue facts remain deterministic. A correct fact about an incorrect candidate is still a semantic failure. V1 sources are preserved in v1_source.zip; V2 source hashes and raw extractions are retained per run.
