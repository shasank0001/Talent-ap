"""Canonicalize a validated plan with catalogue-derived vocabulary and explicit shopper phrases.

Each step preserves meaning: it may add a requirement the shopper explicitly typed, or fix a
representation, but never replaces a validated operator or bound with a weaker one.
"""

import re

from .catalogue import Catalogue, normalise
from .lexicon import term_pattern, unit_fields
from .schema import Constraint, QueryPlan, Target

NUMERIC_FIELDS_WITHOUT_UNITS = {"price_inr", "mrp_inr", "pieces", "pack_of", "containers", "spf"}
STOCK_QUESTION = r"stock me hai|in stock\??|available.*(?:hai|h kya)|available h\b|\bmilega\b"
STOCK_REQUIREMENT = r"stock me ho|available ho|jo available|jo stock|only.*in stock"
PRICE_QUESTION = r"\bprice\b|\brate\b|kitne (?:ka|ke|ki)|kitni ki|\bcost\b|\bkitna\b.*\bka\b"
RANKING_WORDS = (
    r"sabse|cheapest|lowest|sast[ai]|most expensive|costliest|highest|meheng|mehng"
    r"|best rated|top rated|rating"
)
FOLLOW_UP_WORDS = r"\b(?:wali|wala|wale|inme|inmein|in me|among these|in these|andar)\b"
YES_NO_QUESTION = r"\?\s*$|\b(?:hai|h|kya|is it|does it|do they)\b\W*$|^(?:is|does|do)\b"
# Fields that tell variants of one product apart; naming one selects a variant.
VARIANT_FIELDS = {
    "colour",
    "sizes",
    "pack_of",
    "pieces",
    "containers",
    "capacity_l",
    "capacity_ml",
    "volume_ml",
    "material",
    "gender",
}
COSMETIC_CATEGORIES = {"Face Wash", "Hair Oil", "Sunscreen", "Body Lotion", "Shampoo"}


def category_hints(text: str, cat: Catalogue) -> list[str]:
    return cat.lexicon.category_hints(text)


def set_constraint(plan: QueryPlan, field: str, value, evidence: str, op: str = "eq") -> None:
    """Add a requirement; an existing validated bound on the same field and value is kept."""
    for existing in plan.constraints:
        if existing.field == field and existing.value == value and op == "eq":
            return
    plan.constraints = [c for c in plan.constraints if c.field != field]
    plan.constraints.append(Constraint(field=field, op=op, value=value, evidence=evidence))


def operator_near(text: str, start: int, end: int, cat: Catalogue) -> str:
    """Comparison words within a short window around a number decide its operator."""
    window = text[max(0, start - 25) : end + 25]
    if re.search(term_pattern(cat.lexicon.terms("minimum_terms")), window):
        return "gte"
    if re.search(term_pattern(cat.lexicon.terms("below_terms")), window):
        return "lt"
    if re.search(term_pattern(cat.lexicon.terms("maximum_terms")), window):
        return "lte"
    return "eq"


def negated(text: str, start: int, end: int, cat: Catalogue) -> bool:
    window = text[max(0, start - 12) : end + 14]
    return bool(re.search(term_pattern(cat.lexicon.terms("negation_terms")), window))


def apply_category(plan: QueryPlan, text: str, cat: Catalogue, repairs: list[str]) -> list[str]:
    hints = category_hints(text, cat)
    if len(hints) == 1:
        if plan.sub_category != hints[0]:
            repairs.append("category_from_explicit_product_type")
        plan.sub_category = hints[0]
    elif plan.sub_category:
        resolved = cat.resolve(plan.sub_category, cat.sub_categories, 90)
        if len(resolved) == 1:
            plan.sub_category = resolved[0]
    return hints


def apply_support(plan: QueryPlan, text: str, cat: Catalogue, hints: list[str], repairs) -> None:
    """A named supported product type wins; a named unsold class refuses."""
    if hints or plan.sub_category in cat.sub_categories:
        if plan.unsupported_product:
            repairs.append("supported_category_overrides_unsupported_flag")
        plan.unsupported_product = False
    if not hints and cat.lexicon.not_sold_class(text):
        plan.unsupported_product = True
        repairs.append("store_does_not_sell_named_class")


def apply_identities(plan: QueryPlan, text: str, cat: Catalogue, repairs: list[str]) -> None:
    compact = normalise(text)
    for key in ("brand", "product_line"):
        if getattr(plan, key).lower() in {"any", "all", "none", "unknown", "not specified"}:
            setattr(plan, key, "")
    if plan.intent == "compare":
        return
    brands = [b for b in cat.brands if normalise(b) in compact]
    if len(brands) == 1:
        plan.brand = brands[0]
    # The model may omit a split fictional line; an exact compact span can recover it.
    lines = [line for line in cat.lines if len(normalise(line)) >= 5 and normalise(line) in compact]
    if lines:
        longest = max(len(normalise(s)) for s in lines)
        lines = [s for s in lines if len(normalise(s)) == longest]
        if len(lines) == 1:
            plan.product_line = lines[0]
    same_name = plan.brand and normalise(plan.brand) == normalise(plan.product_line)
    if (
        same_name
        and not cat.resolve(plan.brand, cat.brands, 90)
        and cat.resolve(plan.product_line, cat.lines, 99)
    ):
        plan.brand = ""
        repairs.append("known_product_line_is_not_a_brand")


def apply_intent(plan: QueryPlan, low: str) -> None:
    if re.search(r"sabse\s+(?:sast|kam)|cheapest|lowest|sasta|sasti", low) and not re.search(
        r"\bvs\b|\bya\b|\bor\b", low
    ):
        plan.intent = "cheapest"
    elif re.search(r"sabse\s+(?:meheng|mehng)|most expensive|costliest|highest price", low):
        plan.intent = "most_expensive"
    elif re.search(r"\bvs\b|which is cheaper|kaunsa sast|konsa sast", low) and re.search(
        r"\bya\b|\bvs\b|\bor\b", low
    ):
        plan.intent = "compare"
    elif re.search(r"dikha|chahiye|\bshow\b|options", low) and not re.search(PRICE_QUESTION, low):
        plan.intent = "browse"


def relocate_fields(plan: QueryPlan, category: str, cat: Catalogue) -> None:
    """Map near-miss field names to the field the category actually defines."""
    keys = cat.fields_by_category.get(category, set())
    for c in plan.constraints:
        if c.field == "pack_of" and category and "pack_of" not in keys and "pieces" in keys:
            c.field = "pieces"
        if c.field in {"size", "sizes"} and "bed_size" in keys:
            c.field = "bed_size"
        if c.field == "waterproof":
            c.field = "water_resistant"
        if c.field == "capacity_ml" and category in COSMETIC_CATEGORIES:
            c.field = "volume_ml"


def drop_unevidenced_numbers(plan: QueryPlan, low: str, cat: Catalogue, repairs) -> None:
    numeric = {
        f for f, kinds in cat.field_types.items() if kinds == {"number"}
    } | NUMERIC_FIELDS_WITHOUT_UNITS
    retained = []
    for c in plan.constraints:
        if c.field in numeric and c.op not in {"ne", "not_in"}:
            numbers = re.findall(r"\d+(?:\.\d+)?", c.evidence)
            if not numbers or not any(n in low for n in numbers):
                repairs.append(f"removed_unevidenced_numeric_filter:{c.field}")
                continue
        retained.append(c)
    plan.constraints = retained


def identity_spans(plan: QueryPlan, low: str) -> list[tuple[int, int]]:
    spans = []
    for name in (plan.brand, plan.product_line):
        if name:
            found = re.search(re.escape(name.lower()), low)
            if found:
                spans.append(found.span())
    return spans


def apply_catalogue_values(plan: QueryPlan, low: str, category: str, cat: Catalogue) -> None:
    """Typed catalogue values for this category (colour, material, type...) become filters."""
    specs = cat.value_index.get(category, {})
    taken = identity_spans(plan, low)
    found: dict[str, list[tuple[str, re.Match]]] = {}
    for value, (fields, original) in sorted(specs.items(), key=lambda item: -len(item[0])):
        if len(fields) != 1 or field_is_identity_only(fields[0]):
            continue
        for match in re.finditer(r"(?<![\w-])" + re.escape(value) + r"(?![\w-])", low):
            if any(s <= match.start() < e for s, e in taken):
                continue
            taken.append(match.span())
            found.setdefault(fields[0], []).append((original, match))
    asks_about_named_item = (
        plan.intent == "lookup"
        and bool(plan.brand or plan.product_line)
        and bool(re.search(YES_NO_QUESTION, low.strip()))
    )
    for field, matches in found.items():
        if field == "colour" and plan.intent == "compare":
            continue
        if asks_about_named_item and field not in VARIANT_FIELDS:
            # "Is <named item> bluetooth?" asks for its connectivity; it does not filter.
            plan.constraints = [c for c in plan.constraints if c.field != field]
            plan.requested_fields = list(dict.fromkeys([*plan.requested_fields, field]))
            continue
        values = list(dict.fromkeys(v for v, _ in matches))
        negative = [negated(low, m.start(), m.end(), cat) for _, m in matches]
        if len(values) > 1:
            if all(negative) or not any(negative):
                op = "not_in" if all(negative) else "in"
                set_constraint(plan, field, values, " ".join(values), op)
            continue
        set_constraint(plan, field, values[0], values[0], "ne" if negative[0] else "eq")


def field_is_identity_only(field: str) -> bool:
    """Stock words are handled as questions/requirements, not as catalogue values."""
    return field == "stock_status"


def apply_compare_colours(plan: QueryPlan, low: str, cat: Catalogue) -> None:
    if plan.intent != "compare" or plan.targets:
        return
    colours = [c for c in cat.colours if re.search(r"\b" + re.escape(c) + r"\b", low)]
    if len(colours) >= 2:
        plan.constraints = [c for c in plan.constraints if c.field != "colour"]
        plan.targets = [
            Target(constraints=[Constraint(field="colour", value=c, evidence=c)]) for c in colours
        ]


def apply_gender(plan: QueryPlan, low: str, category: str, cat: Catalogue) -> None:
    if "gender" not in cat.fields_by_category.get(category, set()):
        return
    gender = cat.lexicon.gender(low)
    if gender:
        set_constraint(plan, "gender", gender, gender)


def apply_units(plan: QueryPlan, low: str, category: str, cat: Catalogue) -> None:
    keys = cat.fields_by_category.get(category, set())
    for unit_regex, fields in unit_fields(keys).items():
        if len(fields) != 1:
            continue
        found = re.search(r"(\d+(?:\.\d+)?)\s*(?:" + unit_regex + r")\b", low)
        if found:
            op = operator_near(low, found.start(), found.end(), cat)
            set_constraint(plan, fields[0], float(found[1]), found[0], op)


def apply_budget(plan: QueryPlan, low: str, cat: Catalogue) -> re.Match | None:
    """Unitless amounts beside budget words are a price bound; the words set its operator."""
    words = term_pattern(
        cat.lexicon.terms("below_terms") + cat.lexicon.terms("maximum_terms") + ["rs", "₹"]
    )
    for found in re.finditer(
        r"(?:rs\.?|₹)?\s*(\d+(?:[.,]\d+)?)\s*(k)?\b(?!\s*(?:mm|cm|ml|mah|l|w|kg|g|inch|watt|litre|liter|gb|pack|piece|pcs|saal|year|month|din|day))",
        low,
    ):
        window = low[max(0, found.start() - 25) : found.end() + 25]
        if not re.search(words, window):
            continue
        amount = float(found[1].replace(",", "")) * (1000 if found[2] else 1)
        if amount < 50:
            continue
        op = operator_near(low, found.start(), found.end(), cat)
        set_constraint(plan, "price_inr", amount, found[0].strip(), "lte" if op == "eq" else op)
        return found
    return None


def apply_requested_stock(plan: QueryPlan, low: str) -> None:
    question = re.search(STOCK_QUESTION, low)
    requirement = re.search(STOCK_REQUIREMENT, low)
    if question and not requirement:
        plan.constraints = [c for c in plan.constraints if c.field != "stock_status"]
        fields = [f for f in plan.requested_fields if f != "price_inr"] + ["stock_status"]
        plan.requested_fields = list(dict.fromkeys(fields))
        if re.search(PRICE_QUESTION, low):
            plan.requested_fields.insert(0, "price_inr")
    elif requirement:
        set_constraint(plan, "stock_status", "available", requirement[0])


def apply_requested_fields(plan: QueryPlan, low: str, category: str, cat: Catalogue) -> list[str]:
    keys = cat.fields_by_category.get(category, set())
    requested = cat.lexicon.requested_fields(low, keys)
    if "care" in requested and "dishwasher_safe" in requested:
        requested.remove("care")
    if requested and plan.intent == "lookup":
        price = ["price_inr"] if re.search(PRICE_QUESTION, low) else []
        plan.requested_fields = list(dict.fromkeys(requested + price))
        plan.constraints = [c for c in plan.constraints if c.field not in requested]
    if plan.intent in {"browse", "cheapest", "most_expensive", "compare"} and not requested:
        plan.requested_fields = ["price_inr"]
    if re.search(PRICE_QUESTION, low) and plan.route != "policy":
        plan.requested_fields = list(dict.fromkeys(["price_inr", *plan.requested_fields]))
    return requested


def canonicalize(
    plan: QueryPlan, text: str, cat: Catalogue, prior: QueryPlan | None
) -> tuple[QueryPlan, list[str]]:
    """Apply deterministic, catalogue-derived phrase mappings; retain unresolved names."""
    plan = plan.model_copy(deep=True)
    repairs: list[str] = []
    if plan.route == "policy":
        return plan, repairs
    low = text.lower()
    hints = apply_category(plan, text, cat, repairs)
    category = plan.sub_category or (prior.sub_category if prior and plan.follow_up else "")
    if prior and len(text.split()) <= 5 and not hints and re.search(FOLLOW_UP_WORDS, low):
        plan.follow_up = True
        category = plan.sub_category or prior.sub_category
    apply_support(plan, text, cat, hints, repairs)
    apply_identities(plan, text, cat, repairs)
    apply_intent(plan, low)
    relocate_fields(plan, category, cat)
    drop_unevidenced_numbers(plan, low, cat, repairs)
    apply_catalogue_values(plan, low, category, cat)
    apply_compare_colours(plan, low, cat)
    apply_gender(plan, low, category, cat)
    apply_units(plan, low, category, cat)
    budget = apply_budget(plan, low, cat)
    apply_requested_stock(plan, low)
    requested = apply_requested_fields(plan, low, category, cat)
    if budget and not re.search(PRICE_QUESTION, low) and not plan.product_line and not requested:
        plan.intent = "browse"
        plan.requested_fields = ["price_inr"]
    if not plan.sub_category and not plan.brand and not plan.product_line and not plan.follow_up:
        plan.unsupported_product = True
    if plan.intent != "compare":
        plan.targets = []
    return plan, repairs
