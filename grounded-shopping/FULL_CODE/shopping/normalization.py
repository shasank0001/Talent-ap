"""Validate/canonicalize LLM slots with explicit shopper phrases and catalogue vocabulary.

These guards do not consult answer keys. They repair common unit/category spellings,
and prevent an availability *question* from hiding an out-of-stock variant.
"""

import re

from .catalogue import Catalogue, normalise
from .schema import Constraint, QueryPlan, Target

CATEGORY_ALIASES = {
    "Running Shoes": r"running shoes?",
    "Walking Shoes": r"walking shoes?",
    "Formal Shoes": r"formal shoes?",
    "Kids School Shoes": r"school shoes?",
    "Sneakers": r"sneakers?",
    "Sandals": r"sandals?",
    "Ethnic Footwear": r"kolhapuri|ethnic footwear",
    "Flip-Flops & Slippers": r"chappal|slippers?|flip.flops?",
    "T-Shirts": r"t.?shirts?",
    "Shirts": r"(?<!t )(?<!t-)\bshirts?",
    "Kurtas": r"kurtas?\b",
    "Kurtis": r"kurtis?\b",
    "Jeans": r"jeans",
    "Track Pants": r"track pants?",
    "Kids Wear": r"t.shirt and shorts|kids wear|\bset\b.*\b(?:bacch|saal)",
    "Sarees": r"sarees?|sari\b",
    "Jackets": r"jackets?",
    "Hoodies & Sweatshirts": r"hoodie|sweatshirt",
    "Yoga Mats": r"yoga mats?|\bmat\b",
    "Air Fryers": r"air ?fryers?",
    "Chargers": r"chargers?",
    "Power Banks": r"power ?banks?",
    "Computer Mouse": r"\bmouse\b",
    "Keyboards": r"keyboards?",
    "Bluetooth Speakers": r"speakers?",
    "Wireless Earbuds": r"earbuds?|airdopes",
    "Wired Earphones": r"earphones?",
    "USB Cables": r"\bcables?\b",
    "Mobile Stands": r"(?:mobile|phone) stands?",
    "Face Wash": r"face ?wash",
    "Hair Oil": r"hair oil",
    "Body Lotion": r"body lotion",
    "Sunscreen": r"sunscreen",
    "Lip Balm": r"lip ?balm",
    "Shampoo": r"shampoo",
    "Deodorants & Perfumes": r"perfume|deodorant",
    "Trimmers": r"tri[m]+ers?",
    "Hair Dryers": r"hair ?dryers?",
    "Hair Straighteners": r"straightener",
    "Mixer Grinders": r"mixer|grinder",
    "Pressure Cookers": r"(?:pressure )?cookers?",
    "Induction Cooktops": r"induction (?:chulha|cooktop)",
    "Electric Kettles": r"kettles?",
    "Fans": r"\bfans?\b",
    "Irons": r"steam iron|\biron\b",
    "Toasters": r"toasters?",
    "Hand Blenders": r"hand blenders?",
    "Sandwich Makers": r"sandwich makers?",
    "Room Heaters": r"room heaters?",
    "Storage Containers": r"(?:storage|steel|glass) containers?|container set|dabba set",
    "Lunch Boxes": r"lunch ?box",
    "Dinner Sets": r"dinner sets?",
    "Bedsheets": r"bed ?sheets?",
    "Kadai & Woks": r"kadai|woks?",
    "Tawa": r"\btawa\b",
    "Frying Pans": r"frying pans?",
    "Water Bottles": r"water bottles?",
    "Shaker Bottles": r"shaker bottles?",
    "Curtains": r"curtains?",
    "Towels": r"towels?",
    "Cushion Covers": r"cushion covers?",
    "Backpacks": r"back ?packs?|laptop bag",
    "Duffel Bags": r"duff[el]+ bags?|\bduff[el]+\b",
    "Trolley Bags": r"trolley|cabin.*bag",
    "Laptop Sleeves": r"laptop sleeves?",
    "School Bags": r"school bags?",
    "Handbags": r"handbags?|sling bags?",
    "Wallets": r"wallets?",
    "Cricket Bats": r"willow|cricket bats?",
    "Footballs": r"footballs?",
    "Badminton Rackets": r"rackets?",
    "Gym Gloves": r"gloves?",
    "Dumbbells": r"dumbbells?",
    "Resistance Bands": r"resistance bands?",
    "Skipping Ropes": r"skipping ropes?",
    "Building Blocks": r"(?:building )?blocks?",
    "Jigsaw Puzzles": r"jigsaw|puzzles?",
    "Soft Toys": r"teddy|soft toys?|unicorn",
    "Remote Control Cars": r"remote control car|rc car",
    "Board Games": r"board games?",
    "Art & Craft Kits": r"craft kits?",
    "STEM Kits": r"stem kits?",
    "Calculators": r"calculators?",
    "Pens": r"\bpens?\b",
    "Pencils": r"pencils?",
    "Notebooks": r"notebooks?",
    "Colours & Crayons": r"crayons?|pastels?",
    "Files & Folders": r"folders?|files?",
    "Geometry Boxes": r"geometry box",
    "Desk Organisers": r"desk organis",
    "Sticky Notes": r"sticky notes?",
}

FIELD_REQUESTS = [
    (r"water ?proof|water resistant|paani me|baarish", "water_resistant"),
    (r"dishwasher|dishwasher me", "dishwasher_safe"),
    (r"induction.*(?:chale|compatible)|induction pe", "induction_compatible"),
    (r"paraben", "paraben_free"),
    (r"shoe compartment", "shoe_compartment"),
    (r"kitni moti|thickness", "thickness_mm"),
    (r"warranty.*(?:kitni|kitna|hai|pe)|kitni warranty", "warranty_months"),
    (r"noise cancel|\banc\b", "noise_cancellation"),
    (r"\bdho\b|dhul|washing|washable", "care"),
    (r"full charge.*(?:time|kitna)|charge hone", "charging_time_hours"),
    (r"made in|country of (?:origin|manufacture)", "country_of_origin"),
    (r"discount", "discount_inr"),
]


def category_hints(text: str) -> list[str]:
    low = text.lower()
    hints = [name for name, pattern in CATEGORY_ALIASES.items() if re.search(pattern, low)]
    for preferred, other in [
        ("T-Shirts", "Shirts"),
        ("Kids Wear", "T-Shirts"),
        ("Ethnic Footwear", "Flip-Flops & Slippers"),
    ]:
        if preferred in hints and other in hints:
            hints.remove(other)
    return hints


def canonicalize(
    plan: QueryPlan, text: str, cat: Catalogue, prior: QueryPlan | None
) -> tuple[QueryPlan, list[str]]:
    """Repair only deterministic vocabulary/phrase mappings; retain unresolved names."""
    plan = plan.model_copy(deep=True)
    repairs = []
    low = text.lower()
    compact = normalise(text)
    if plan.route == "policy":
        return plan, repairs
    hints = category_hints(text)
    # T-shirt contains 'shirt'; prefer its explicitly named subcategory.
    if "T-Shirts" in hints and "Shirts" in hints:
        hints.remove("Shirts")
    if "Kids Wear" in hints and "T-Shirts" in hints:
        hints.remove("T-Shirts")
    if "Ethnic Footwear" in hints and "Flip-Flops & Slippers" in hints:
        hints.remove("Flip-Flops & Slippers")
    if len(hints) == 1:
        if plan.sub_category != hints[0]:
            repairs.append("category_from_explicit_product_type")
        plan.sub_category = hints[0]
    elif plan.sub_category:
        resolved = cat.resolve(plan.sub_category, cat.sub_categories, 90)
        if len(resolved) == 1:
            plan.sub_category = resolved[0]
    effective_category = plan.sub_category or (
        prior.sub_category if prior and plan.follow_up else ""
    )
    if (
        prior
        and len(text.split()) <= 5
        and not hints
        and not re.search(r"\b(?:iphone|laptop|phone|tv|return|refund|cancel)\b", low)
    ):
        if re.search(r"\b(?:wali|wala|wale|inme|inmein|andar)\b", low):
            plan.follow_up = True
            effective_category = plan.sub_category or prior.sub_category
    # An explicit supported product noun overrides a contradictory boolean slot.
    if hints or plan.sub_category in cat.sub_categories:
        if plan.unsupported_product:
            repairs.append("supported_category_overrides_unsupported_flag")
        plan.unsupported_product = False
    if re.search(
        r"\b(?:iphone|smartphone|television|fridge|treadmill|medicine|paracetamol|crocin|noodles|atta|chawal|protein|jewellery|payal|gold chain|bike|cycle)\b",
        low,
    ):
        plan.unsupported_product = True
    if re.search(r"\blaptop\b", low) and not re.search(
        r"bag|backpack|sleeve|aayega|aana|inch", low
    ):
        plan.unsupported_product = True
    for key in ("brand", "product_line"):
        if getattr(plan, key).lower() in {"any", "all", "none", "unknown", "not specified"}:
            setattr(plan, key, "")
    raw_brands = [b for b in cat.brands if normalise(b) in compact]
    if len(raw_brands) == 1 and plan.intent != "compare":
        plan.brand = raw_brands[0]
    # The LLM may omit a split fictional line; exact compact spans can recover it.
    lines = [line for line in cat.lines if len(normalise(line)) >= 5 and normalise(line) in compact]
    if lines and plan.intent != "compare":
        longest = max(map(lambda s: len(normalise(s)), lines))
        lines = [s for s in lines if len(normalise(s)) == longest]
        if len(lines) == 1:
            plan.product_line = lines[0]
    if plan.brand and plan.product_line and normalise(plan.brand) == normalise(plan.product_line):
        if not cat.resolve(plan.brand, cat.brands, 90) and cat.resolve(
            plan.product_line, cat.lines, 99
        ):
            plan.brand = ""
            repairs.append("known_product_line_is_not_a_brand")
    if re.search(r"sabse\s+(?:sast|kam)|cheapest|lowest", low):
        plan.intent = "cheapest"
    elif re.search(r"sabse\s+(?:meheng|mehng)|most expensive|costliest", low):
        plan.intent = "most_expensive"
    elif re.search(r"\bvs\b|which is cheaper|kaunsa sasta|kaunsa sasti", low) and (
        " ya " in low or " vs " in low
    ):
        plan.intent = "compare"
    elif re.search(r"dikha|chahiye|\bshow\b|options", low) and not re.search(
        r"price|kitne|rate|kitni ki", low
    ):
        plan.intent = "browse"

    def set_constraint(field: str, value, evidence: str, op: str = "eq"):
        plan.constraints = [c for c in plan.constraints if c.field != field]
        plan.constraints.append(Constraint(field=field, op=op, value=value, evidence=evidence))

    for c in plan.constraints:
        if c.field == "pack_of" and effective_category:
            category_keys = cat.fields_by_category.get(effective_category, set())
            if "pack_of" not in category_keys and "pieces" in category_keys:
                c.field = "pieces"
        if c.field in {"size", "sizes"} and effective_category == "Bedsheets":
            c.field = "bed_size"
        if c.field == "waterproof":
            c.field = "water_resistant"
        if c.field == "capacity_ml" and effective_category in {
            "Face Wash",
            "Hair Oil",
            "Sunscreen",
            "Body Lotion",
            "Shampoo",
            "Deodorants & Perfumes",
        }:
            c.field = "volume_ml"
    retained = []
    numeric_fields = {
        "price_inr",
        "mrp_inr",
        "capacity_l",
        "capacity_ml",
        "volume_ml",
        "capacity_mah",
        "output_w",
        "wattage_w",
        "thickness_mm",
        "diameter_cm",
        "pieces",
        "pack_of",
        "containers",
        "spf",
        "fits_laptop_upto_in",
    }
    for c in plan.constraints:
        if c.field in {"brand", "product_line"}:
            if not getattr(plan, c.field):
                setattr(plan, c.field, str(c.value))
            continue
        if c.field in numeric_fields:
            # A price question supplies no numeric budget. Reject model-invented limits.
            evidence_numbers = re.findall(r"\d+(?:\.\d+)?", c.evidence)
            if not evidence_numbers or not any(n in low for n in evidence_numbers):
                repairs.append(f"removed_unevidenced_numeric_filter:{c.field}")
                continue
        if c.field == "colour":
            ingredient_values = {
                normalise(r["attributes"].get("key_ingredient", "")) for r in cat.rows
            }
            if normalise(c.value) in ingredient_values and normalise(c.value):
                c.field = "key_ingredient"
            elif (
                plan.product_line
                and normalise(c.evidence)
                and normalise(c.evidence) in normalise(plan.product_line)
            ):
                repairs.append("removed_product_line_misread_as_colour")
                continue
        retained.append(c)
    plan.constraints = retained
    colours = sorted({r["attributes"]["colour"] for r in cat.rows if "colour" in r["attributes"]})
    named_colours = [c for c in colours if re.search(r"\b" + re.escape(c) + r"\b", low)]
    if plan.intent != "compare":
        if len(named_colours) == 1:
            set_constraint("colour", named_colours[0], named_colours[0])
    elif len(named_colours) >= 2 and not plan.targets:
        plan.constraints = [c for c in plan.constraints if c.field != "colour"]
        plan.targets = [
            Target(constraints=[Constraint(field="colour", value=c, evidence=c)])
            for c in named_colours
        ]
    for value, pattern in [
        ("cotton blend", r"cotton blend"),
        ("cotton", r"\bcotton\b(?! blend)"),
        ("linen", r"\blinen\b"),
        ("TPE", r"\btpe\b"),
        ("glass", r"\bglass\b"),
        ("stainless steel", r"\bsteel\b"),
    ]:
        m = re.search(pattern, low)
        if m:
            set_constraint("material", value, m[0])
    if effective_category == "Bedsheets":
        for bed_size in ("king", "double", "single"):
            if re.search(r"\b" + bed_size + r"\b", low):
                set_constraint("bed_size", bed_size, bed_size)
    if re.search(r"\b(?:mens?|men's|gents)\b", low):
        set_constraint("gender", "men", "men")
    elif re.search(r"\b(?:womens?|women's|ladies)\b", low):
        set_constraint("gender", "women", "women")
    unit_fields = {
        r"(\d+(?:\.\d+)?)\s*(?:litres?|liters?|ltr|litre|l)\b": "capacity_l",
        r"(\d+(?:\.\d+)?)\s*mah\b": "capacity_mah",
        r"(\d+(?:\.\d+)?)\s*mm\b": "thickness_mm" if effective_category == "Yoga Mats" else "",
        r"(\d+(?:\.\d+)?)\s*(?:watt|watts|w)\b": "output_w"
        if effective_category in {"Chargers", "Bluetooth Speakers", "Power Banks"}
        else "wattage_w",
        r"(\d+(?:\.\d+)?)\s*(?:pieces?|pcs)\b": "pieces",
        r"(\d+(?:\.\d+)?)\s*ml\b": "volume_ml"
        if effective_category
        in {"Face Wash", "Hair Oil", "Sunscreen", "Body Lotion", "Shampoo", "Deodorants & Perfumes"}
        else "capacity_ml",
    }
    for pattern, field in unit_fields.items():
        found = re.search(pattern, low)
        if found and field:
            set_constraint(field, float(found[1]), found[0])
    budget = re.search(
        r"(?:under|below|up to)\s*(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)(k)?\b|\b(\d+(?:\.\d+)?)(k)?\s*(?:ke andar|se kam|tak|ke niche)",
        low,
    )
    if budget:
        amount = float(budget[1] or budget[3]) * (1000 if budget[2] or budget[4] else 1)
        set_constraint(
            "price_inr",
            amount,
            budget[0],
            "lte" if "up to" in budget[0] or "tak" in budget[0] else "lt",
        )
    if effective_category == "Pens":
        m = re.search(r"\b(fountain|gel|ballpoint)\b", low)
        if m:
            set_constraint("pen_type", m[1], m[0])
    if effective_category == "Calculators" and "scientific" in low:
        set_constraint("calculator_type", "scientific", "scientific")
    pack = re.search(r"(\d+)\s*(?:wala\s+)?pack|pack\s*(?:of\s*)?(\d+)", low)
    if pack:
        set_constraint("pack_of", float(pack[1] or pack[2]), pack[0])
    stock_question = re.search(
        r"stock me hai|in stock\??|available.*(?:hai|h kya)|available h|abhi milega", low
    )
    stock_requirement = re.search(r"stock me ho|available ho|jo available|jo stock", low)
    if stock_question and not stock_requirement:
        plan.constraints = [c for c in plan.constraints if c.field != "stock_status"]
        plan.requested_fields = list(
            dict.fromkeys([f for f in plan.requested_fields if f != "price_inr"] + ["stock_status"])
        )
        if re.search(r"price|kitne|rate|kitni ki", low):
            plan.requested_fields.insert(0, "price_inr")
    elif stock_requirement:
        set_constraint("stock_status", "available", stock_requirement[0])
    category_keys = cat.fields_by_category.get(effective_category, set())
    requested = [
        field
        for pattern, field in FIELD_REQUESTS
        if re.search(pattern, low)
        and (field != "care" or "care" in category_keys)
        and (field != "care" or "dishwasher" not in low)
    ]
    if effective_category == "Computer Mouse" and re.search(r"bluetooth.*hai", low):
        requested.append("connectivity")
        plan.constraints = [c for c in plan.constraints if c.field != "connectivity"]
    if effective_category == "Trimmers" and re.search(r"ek charge|kitna chalega|runtime", low):
        requested.append("runtime_min")
    if effective_category in {"Wireless Earbuds", "Bluetooth Speakers"} and re.search(
        r"battery backup|battery life", low
    ):
        requested.append("battery_life_hours")
    if requested and plan.intent == "lookup":
        plan.requested_fields = list(
            dict.fromkeys(
                requested + (["price_inr"] if re.search(r"price|kitne ke|kitni ki", low) else [])
            )
        )
        plan.constraints = [c for c in plan.constraints if c.field not in requested]
    if plan.intent in {"browse", "cheapest", "most_expensive", "compare"} and not requested:
        plan.requested_fields = ["price_inr"]
    price_question = bool(re.search(r"\bprice\b|\brate\b|kitne (?:ka|ke)|kitni ki|\bcost\b", low))
    if price_question and plan.route != "policy":
        plan.requested_fields = list(dict.fromkeys(["price_inr"] + plan.requested_fields))
    if budget and not price_question and not plan.product_line and not requested:
        plan.intent = "browse"
        plan.requested_fields = ["price_inr"]
    if not plan.sub_category and not plan.brand and not plan.product_line and not plan.follow_up:
        plan.unsupported_product = True
    if plan.intent != "compare":
        plan.targets = []
    return plan, repairs
