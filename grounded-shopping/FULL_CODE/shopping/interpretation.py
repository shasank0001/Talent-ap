"""Interpret current-turn edits, validate their evidence, and repair once if needed."""

import re
import unicodedata

from rapidfuzz import fuzz

from .catalogue import Catalogue, name_spelling, normalise
from .context import VALUE_ALIASES, ContextBuilder
from .normalization import CATEGORY_ALIASES, canonicalize
from .prompts import PARSER_SYSTEM
from .schema import Conversation, Extraction, QueryPlan, Target


class InterpretationError(ValueError):
    """An uncertain interpretation is different from verified catalogue absence."""


def source_present(evidence: str, text: str) -> bool:
    def fold(s):
        return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s).casefold()).strip()

    return bool(evidence.strip()) and fold(evidence) in fold(text)


class Interpreter:
    def __init__(self, catalogue: Catalogue, model):
        self.catalogue = catalogue
        self.context = ContextBuilder(catalogue)
        self.model = model

    def extract(self, question: str, state: Conversation, trace: dict) -> QueryPlan:
        ranking = (
            "cheapest"
            if re.search(r"cheapest|sast[ai]|lowest", question, re.I)
            else "most_expensive"
            if re.search(r"most expensive|meheng|mehng", question, re.I)
            else None
        )
        rank_words = {
            "inme",
            "inmein",
            "se",
            "sabse",
            "sasti",
            "sasta",
            "wali",
            "wala",
            "wale",
            "kitne",
            "kitni",
            "ki",
            "ka",
            "ke",
            "hai",
            "h",
            "kaunsa",
            "kaunsi",
            "konsa",
            "which",
            "is",
            "the",
            "cheapest",
            "among",
            "these",
            "those",
            "of",
            "lowest",
            "most",
            "expensive",
            "price",
            "bhi",
            "batao",
            "please",
            "tell",
            "me",
            "and",
            "also",
        }
        if state.plan and ranking and set(re.findall(r"[a-z]+", question.lower())) <= rank_words:
            trace.update(
                extracted={"operation": "refine_search", "intent": ranking},
                interpretation_attempts=[
                    {"status": "valid", "router": "pure_ranking_of_active_search"}
                ],
            )
            return QueryPlan(
                operation="refine_search",
                follow_up=True,
                route="product",
                intent=ranking,
                requested_fields=["price_inr"],
            )
        policy_phrase = re.search(
            r"\b(?:returns?|refund|exchange|cancel|delivery|shipping|dispatch|deliver|cod|coupons?|gst|restocking|loyalty|coins|emi|support|tracking|pre[ -]?order)\b|gift[ -]?wrap|price match|warranty.*claim|claim.*warranty|store.*(?:kahan|where)",
            question,
            re.I,
        )
        policy_phrase = policy_phrase or re.search(r"paise.*wapas|wapas.*paise", question, re.I)
        mixed = (
            policy_phrase
            and bool(re.search(r"\b(?:and|aur)\b", question, re.I))
            and bool(re.search(r"price|kitne|kitni ki|stock", question, re.I))
            and bool(self.context.build(question, state)["explicit_categories"])
        )
        if policy_phrase and not mixed:
            trace.update(
                parser_skipped_for_policy=True,
                extracted={"route": "policy", "evidence": policy_phrase[0]},
                interpretation_attempts=[
                    {"status": "valid", "router": "explicit_store_policy_phrase"}
                ],
            )
            return QueryPlan(route="policy", requested_fields=[], operation="new_search")
        context = self.context.build(question, state)
        schema = self.context.schema(context)
        pending = [
            {
                "product_id": pid,
                "title": self.catalogue.by_id[pid]["title"],
                "attributes": self.catalogue.by_id[pid]["attributes"],
            }
            for pid in state.pending_ids[:10]
            if pid in self.catalogue.by_id
        ]
        payload = {
            "current_question": question,
            "active_search": state.plan.model_dump() if state.plan else None,
            "pending_variants": pending,
            "recent_questions": state.history[-2:],
            "catalogue_context": context,
        }
        trace["parser_context"] = context
        trace["interpretation_attempts"] = []
        for attempt in range(2):
            extraction = self.model.structured(PARSER_SYSTEM, payload, schema)
            if mixed:
                extraction.route = "both"
            elif (
                re.search(r"\bvs\b|kaunsa sasta|which is cheaper", question, re.I)
                and not policy_phrase
            ):
                extraction.route = "product"
            trace["extracted"] = extraction.model_dump()
            try:
                plan, notes = self.validate(extraction, question, state, context)
                trace["interpretation_attempts"].append({"status": "valid", "repairs": notes})
                trace["normalized_delta"] = plan.model_dump()
                trace["normalization_repairs"] = notes
                return plan
            except InterpretationError as error:
                trace["interpretation_attempts"].append({"status": "invalid", "error": str(error)})
                if attempt:
                    raise
                payload = {
                    **payload,
                    "validation_errors": str(error),
                    "rejected_extraction": extraction.model_dump(),
                    "repair_instruction": "Correct the interpretation using only current-question evidence. Do not relax a real requirement to find products. Copy no old slots; the app retains validated state.",
                }
        raise AssertionError("Unreachable bounded repair loop")

    def validate(
        self, extraction: Extraction, question: str, state: Conversation, context: dict
    ) -> tuple[QueryPlan, list[str]]:
        errors, notes = [], []
        if extraction.route == "policy":
            return QueryPlan(
                route="policy", requested_fields=[], operation=extraction.operation
            ), []
        operation = extraction.operation
        explicit = context["explicit_categories"]
        if state.plan:
            if len(explicit) == 1 and explicit[0] != state.plan.sub_category:
                operation = "new_search"
            elif (
                re.search(
                    r"\b(?:inme|inmein|in these|among these|those|these|wali|wala|wale)\b",
                    question,
                    re.I,
                )
                and not explicit
            ):
                operation = "resolve_variant" if state.pending_ids else "refine_search"
                notes.append("elliptical_reply_retains_active_search")
        else:
            operation = "new_search"
        if operation == "resolve_variant" and not state.pending_ids:
            operation = "refine_search" if state.plan else "new_search"
        category = explicit[0] if len(explicit) == 1 else extraction.sub_category
        if not category and operation != "new_search" and state.plan:
            category = state.plan.sub_category
        if not category and len(context["allowed_categories"]) == 1:
            category = context["allowed_categories"][0]
        specs = {**context["fields"], **self.context.specs.get(category, {})}
        if (
            state.plan
            and not explicit
            and self.modifier_only(
                question,
                state.plan.sub_category,
                {**context["fields"], **self.context.specs.get(state.plan.sub_category, {})},
            )
        ):
            operation = "resolve_variant" if state.pending_ids else "refine_search"
            category = state.plan.sub_category
            notes.append("field_only_turn_retains_active_search")

        def identity(mention, field):
            if not mention.text:
                return ""
            if not source_present(mention.evidence, question):
                if state.plan and normalise(mention.text) == normalise(getattr(state.plan, field)):
                    notes.append(f"ignored_repeated_old_identity:{field}")
                    return ""
                errors.append(f"{field} needs a verbatim current-question evidence phrase")
                return ""
            if normalise(mention.text) not in normalise(mention.evidence):
                words = re.findall(r"[\w]+", mention.evidence)
                spans = [
                    " ".join(words[i : i + n])
                    for n in range(1, 4)
                    for i in range(len(words) - n + 1)
                ]
                closest = max(
                    spans,
                    key=lambda s: fuzz.ratio(normalise(s), normalise(mention.text)),
                    default="",
                )
                if fuzz.ratio(normalise(closest), normalise(mention.text)) >= 85 or (
                    field == "brand" and name_spelling(closest) == name_spelling(mention.text)
                ):
                    notes.append(f"preserved_source_spelling:{field}")
                    return closest
                errors.append(
                    f"{field} must preserve the shopper's spelling, not substitute {mention.text!r} for {mention.evidence!r}"
                )
            if self.description_only(mention.text, category, specs):
                if re.search(r"\bbrand\b|model name", mention.evidence, re.I):
                    errors.append(
                        f"The explicitly named {field} is ambiguous with a product descriptor"
                    )
                else:
                    notes.append(f"description_is_not_an_identity:{field}")
                    return ""
            return mention.text

        brand = identity(extraction.brand, "brand")
        line = identity(extraction.product_line, "product_line")

        def constraint(c):
            c = c.model_copy(deep=True)
            if c.op == "in" and not isinstance(c.value, list):
                c.op = "contains" if specs.get(c.field, {}).get("type") == "list" else "eq"
                notes.append(f"canonicalized_single_member_operator:{c.field}")
            # Explicit unitless budget phrases determine their field and full number,
            # even if the model copies an earlier measurement into that slot.
            budget = re.search(
                r"(?:under|below|up to)\s*(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)(k)?\b|\b(\d+(?:\.\d+)?)(k)?\s*(?:ke andar|se kam|tak|ke niche)",
                c.evidence,
                re.I,
            )
            measurement_unit = re.search(
                r"\b(?:mm|cm|ml|mah|litres?|liters?|watt|watts|kg|inch|inches|thickness|capacity|weight)\b",
                c.evidence,
                re.I,
            )
            if budget and not measurement_unit and source_present(c.evidence, question):
                c.field = "price_inr"
                c.value = float(budget[1] or budget[3]) * (1000 if budget[2] or budget[4] else 1)
                c.op = "lte" if re.search(r"up to|\btak\b", budget[0], re.I) else "lt"
                notes.append("budget_field_and_value_derived_from_source")
            if (
                operation != "new_search"
                and state.plan
                and any(
                    c.field == p.field and c.value == p.value and c.op == p.op
                    for p in state.plan.constraints
                )
            ):
                notes.append(f"ignored_unchanged_stored_constraint:{c.field}")
                return None
            if not source_present(c.evidence, question):
                old = state.plan.constraints if state.plan else []
                if any(c.field == p.field and c.value == p.value and c.op == p.op for p in old):
                    notes.append(f"ignored_repeated_old_constraint:{c.field}")
                    return None
                errors.append(f"Filter {c.field}={c.value!r} has no current-question evidence")
                return None
            if c.field == "unknown":
                c.field = "unlisted_requirement:" + c.evidence
                return c
            spec = specs.get(c.field)
            if spec is None or spec.get("requested_only"):
                errors.append(
                    f"{c.field} is not a filter for {category}; select an applicable field or unknown"
                )
                return None
            if (
                (spec["type"] == "boolean" or c.field == "stock_status")
                and extraction.intent == "lookup"
                and any(item.field == c.field for item in extraction.requested_fields)
            ) and not re.search(
                r"jo stock|stock me ho|available ho|only.*in stock", question, re.I
            ):
                notes.append(f"requested_feature_is_not_a_filter:{c.field}")
                return None
            if spec["type"] == "boolean":
                if isinstance(c.value, str) and c.value.lower() in {"true", "false"}:
                    c.value = c.value.lower() == "true"
                if not isinstance(c.value, bool):
                    # IPX7 is a rating value, not a boolean resistance claim.
                    possible = self.value_fields(c.value, specs)
                    if len(possible) == 1:
                        c.field = possible[0]
                        spec = specs[c.field]
                        notes.append("relocated_value_to_matching_category_field")
                    else:
                        errors.append(
                            f"{c.field} needs a boolean; {c.value!r} does not establish yes/no"
                        )
                        return None
                if spec["type"] == "boolean":
                    aliases = {
                        "water_resistant": r"waterproof|water resistant|baarish|paani",
                        "induction_compatible": r"induction",
                        "dishwasher_safe": r"dishwasher",
                        "auto_shutoff": r"auto.*(?:cut.?off|shut.?off)",
                        "has_mic": r"\bmic\b|microphone",
                        "laptop_compartment": r"laptop wala|laptop compartment",
                        "rain_cover": r"rain cover",
                        "anti_slip": r"anti.?slip|non.?slip",
                    }
                    explicit = normalise(c.field) in normalise(c.evidence) or bool(
                        re.search(aliases.get(c.field, r"(?!)"), c.evidence, re.I)
                    )
                    negative = bool(
                        re.search(r"\b(?:no|not|without|nahi|nahin)\b", c.evidence, re.I)
                    )
                    if not explicit or (c.value is False and not negative):
                        errors.append(
                            f"Boolean filter {c.field}={c.value} needs explicit feature/negation evidence"
                        )
                        return None
            if spec["type"] == "number":
                try:
                    if isinstance(c.value, bool):
                        raise ValueError("boolean is not a measurement")
                    c.value = float(c.value)
                except (ValueError, TypeError):
                    errors.append(f"{c.field} requires a number")
                    return None
                numbers = [float(v) for v in re.findall(r"\d+(?:\.\d+)?", c.evidence)]
                allowed = numbers + [
                    n * 1000 for n in numbers if re.search(r"\d\s*k\b", c.evidence, re.I)
                ]
                if not any(abs(c.value - n) < 1e-6 for n in allowed):
                    errors.append(
                        f"Numeric filter {c.field}={c.value} is not supported by {c.evidence!r}"
                    )
                    return None
            if spec["type"] in {"string", "list"}:
                raw_values = c.value if isinstance(c.value, list) else [c.value]
                for value in raw_values:
                    literal = (
                        bool(re.search(r"\b" + re.escape(str(value)) + r"\b", c.evidence, re.I))
                        if len(str(value)) <= 2
                        else normalise(value) in normalise(c.evidence)
                    )
                    alias = any(
                        normalise(value) == normalise(canonical)
                        and source_present(phrase, c.evidence)
                        for phrase, canonical in VALUE_ALIASES.get(c.field, {}).items()
                    )
                    size_alias = (
                        c.field == "sizes"
                        and bool(
                            re.search(r"\d+\s*-\s*\d+\s*(?:saal|years?|y)\b", c.evidence, re.I)
                        )
                        and re.sub(r"\D", "", str(value)) == re.sub(r"\D", "", c.evidence)
                    )
                    if not literal and not alias and not size_alias:
                        errors.append(
                            f"Filter value {value!r} is not supported by its quoted phrase {c.evidence!r}"
                        )
            if spec["type"] in {"string", "list"} and c.field != "stock_status":
                raw = c.value if isinstance(c.value, list) else [c.value]
                canonical = {normalise(v): v for v in spec.get("values", [])}
                for value in raw:
                    if normalise(value) in canonical:
                        continue
                    other = self.value_fields(value, specs)
                    if len(raw) == 1 and len(other) == 1 and other[0] != c.field:
                        notes.append(f"relocated:{c.field}->{other[0]}")
                        c.field = other[0]
                        break
                    if normalise(str(value)) not in normalise(c.evidence):
                        errors.append(
                            f"Value {value!r} is neither a known {c.field} nor quoted by the shopper"
                        )
                # An explicitly unknown value remains a real requirement: no silent widening.
            return c

        constraints = [
            value for c in extraction.constraints if (value := constraint(c)) is not None
        ]
        removals = []
        for item in extraction.remove_constraints:
            if any(c.field == item.field for c in constraints):
                notes.append(f"replacement_already_updates:{item.field}")
                continue
            if not source_present(item.evidence, question) or not re.search(
                r"remove|without|no .*limit|hata|forget|drop|clear", question, re.I
            ):
                errors.append(
                    "Removing a constraint requires an explicit current-turn removal request"
                )
            else:
                removals.append(item.field)
        requested = []
        for item in extraction.requested_fields:
            if not source_present(item.evidence, question):
                if item.field == "price_inr" and extraction.intent in {
                    "browse",
                    "cheapest",
                    "most_expensive",
                    "compare",
                }:
                    requested.append(item.field)
                elif state.plan and item.field in state.plan.requested_fields:
                    notes.append("retained_previous_requested_fields")
                else:
                    errors.append(f"Requested field {item.field} needs current-question evidence")
            else:
                requested.append(
                    "unlisted_information:" + item.evidence
                    if item.field == "unknown"
                    else item.field
                )
        targets = []
        for target in extraction.targets:
            targets.append(
                Target(
                    brand=identity(target.brand, "brand"),
                    product_line=identity(target.product_line, "product_line"),
                    constraints=[v for c in target.constraints if (v := constraint(c)) is not None],
                )
            )
        if errors:
            raise InterpretationError("; ".join(dict.fromkeys(errors)))
        plan = QueryPlan(
            route=extraction.route,
            intent=extraction.intent,
            operation=operation,
            follow_up=operation != "new_search",
            sub_category=category,
            product_type=extraction.product_type,
            brand=brand,
            product_line=line,
            constraints=constraints,
            requested_fields=list(dict.fromkeys(requested)),
            targets=targets,
            unsupported_product=extraction.unsupported_product,
            remove_constraints=removals,
        )
        plan, canonical_notes = canonicalize(plan, question, self.catalogue, state.plan)
        # A category selected by the model is not evidence the requested type exists.
        anchored_name = any(
            self.context.mentioned(v["product_line"], question)
            for v in context["identity_candidates"]
        )
        anchored_category = bool(explicit) or anchored_name
        if operation == "new_search" and not anchored_category:
            resolved_brand = (
                self.catalogue.resolve(plan.brand, self.catalogue.brands, 90) if plan.brand else []
            )
            resolved_line = (
                self.catalogue.resolve(plan.product_line, self.catalogue.lines, 90)
                if plan.product_line
                else []
            )
            if not resolved_brand and not resolved_line:
                plan.unsupported_product = True
                notes.append("no_supported_product_type_or_identity_anchor")
        # State operations are application decisions; the legacy vocabulary guards may not reset them.
        plan.operation = operation
        plan.follow_up = operation != "new_search"
        if not plan.requested_fields and operation == "new_search" and plan.route != "policy":
            plan.requested_fields = ["price_inr"]
        # Compact duplicate conditions introduced by equivalent catalogue aliases.
        unique = {}
        for c in plan.constraints:
            unique[(c.field, c.op, str(c.value))] = c
        plan.constraints = list(unique.values())
        return plan, notes + canonical_notes

    @staticmethod
    def value_fields(value, specs) -> list[str]:
        return [
            field
            for field, spec in specs.items()
            if spec.get("type") in {"string", "list"}
            and any(normalise(v) == normalise(value) for v in spec.get("values", []))
        ]

    @staticmethod
    def description_only(text: str, category: str, specs: dict) -> bool:
        remaining = text.lower()
        pattern = CATEGORY_ALIASES.get(category)
        if pattern:
            remaining = re.sub(pattern, " ", remaining)
        values = [
            str(v).lower()
            for spec in specs.values()
            for v in spec.get("values", [])
            if isinstance(v, str)
        ]
        for phrase in sorted(values, key=len, reverse=True):
            remaining = re.sub(r"\b" + re.escape(phrase) + r"\b", " ", remaining)
        remaining = re.sub(r"\d+(?:\.\d+)?\s*(?:w|ml|mah|cm|mm|l|kg|g)?\b", " ", remaining)
        generic = {
            "size",
            "pack",
            "pieces",
            "piece",
            "set",
            "of",
            "for",
            "with",
            "wall",
            "wala",
            "wali",
            "wale",
            "mens",
            "women",
            "men",
            "kids",
            "small",
            "large",
            "litre",
            "litres",
            "liter",
            "liters",
            "ltr",
            "watt",
            "watts",
            "inch",
            "inches",
            "gram",
            "grams",
        }
        generic.update(word for key in specs for word in key.split("_"))
        return not [w for w in re.findall(r"[a-z]+", remaining) if w not in generic]

    @classmethod
    def modifier_only(cls, text: str, category: str, specs: dict) -> bool:
        modifiers = r"\b(?:only|just|make|it|actually|instead|change|to|the|one|ones|please|under|below|up|without|remove|budget|limit|no|me|hai|h|ka|ki|ke|andar|se|kam|tak|colour|color|wali|wala|wale|ho|available)\b"
        remaining = re.sub(modifiers, " ", text, flags=re.I)
        return cls.description_only(remaining, category, specs)
