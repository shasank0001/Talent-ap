"""Interpret current-turn edits, validate their evidence, and repair once if needed."""

import re

from .catalogue import Catalogue, normalise
from .context import ContextBuilder
from .lexicon import term_pattern
from .normalization import RANKING_WORDS, NormalizationConflict, canonicalize
from .prompts import PARSER_SYSTEM
from .schema import Conversation, Extraction, QueryPlan
from .validation import ExtractionValidator, source_present


class InterpretationError(ValueError):
    """An uncertain interpretation is different from verified catalogue absence."""


__all__ = ["InterpretationError", "Interpreter", "source_present"]


REPAIR_INSTRUCTION = (
    "Correct the interpretation using only current-question evidence. Do not relax a real "
    "requirement to find products. Copy no old slots; the app retains validated state."
)
PRODUCT_QUESTION = (
    r"\bprice\b|\brate\b|kitne (?:ka|ke|ki)|kitni ki|\bcost\b|stock|available|dikha|\bshow\b"
    r"|options|chahiye|\bvs\b|cheapest|sast[ai]|\d+\s*(?:k\b|rs|₹|ke andar|tak|se kam)|under \d"
)
SEARCH_INTENTS = {"browse", "cheapest", "most_expensive", "highest_rated", "compare"}
MODIFIER_WORDS = (
    r"\b(?:only|just|make|it|actually|instead|change|to|the|one|ones|please|under|below|up"
    r"|without|remove|budget|limit|no|me|hai|h|ka|ki|ke|andar|se|kam|tak|colour|color"
    r"|wali|wala|wale|ho|available)\b"
)


class Interpreter:
    def __init__(self, catalogue: Catalogue, model, normalization_mode: str = "rewrite"):
        if normalization_mode not in {"rewrite", "conflict_retry"}:
            raise ValueError(f"Unknown normalization mode: {normalization_mode}")
        self.normalization_mode = normalization_mode
        self.catalogue = catalogue
        self.context = ContextBuilder(catalogue)
        self.model = model
        self.policy_pattern = term_pattern(catalogue.lexicon.terms("policy_terms"))

    def type_matches_category(self, product_type: str, category: str) -> bool:
        """The model's own product description uses the chosen category's vocabulary."""
        pattern = self.catalogue.lexicon.category_patterns.get(category)
        return bool(pattern and product_type and pattern.search(product_type.lower()))

    def product_anchored(self, question: str, context: dict) -> bool:
        """The shopper named a product type, a known line, or a distinctive catalogue value."""
        return bool(
            context["explicit_categories"]
            or context["weak_categories"]
            or any(
                self.context.mentioned(v["product_line"], question)
                for v in context["identity_candidates"]
            )
        )

    def product_question(self, question: str, context: dict) -> bool:
        """A named product plus a price, stock, browsing, budget, comparison or feature ask."""
        if not self.product_anchored(question, context):
            return False
        low = question.lower()
        if re.search(PRODUCT_QUESTION, low):
            return True
        fields = set()
        for category in context["explicit_categories"] or context["allowed_categories"][:4]:
            fields |= self.catalogue.fields_by_category.get(category, set())
        features = set(self.catalogue.lexicon.requested_fields(low, fields))
        # Warranty duration is a product fact, but "warranty claim" wording is policy.
        return bool(features - {"warranty_months"})

    def policy_or_both(self, plan: QueryPlan, trace: dict) -> QueryPlan:
        """A policy question that also names a product keeps the product part only when the
        parsed plan is a search: a browsing/ranking intent or a filter on a catalogue field."""
        fields = {f for keys in self.catalogue.fields_by_category.values() for f in keys}
        searching = plan.intent in SEARCH_INTENTS or any(
            c.field in fields | {"price_inr"} for c in plan.constraints
        )
        if searching and not plan.unsupported_product:
            plan.route = "both"
            trace["router"] = "policy_phrase_with_product_search"
            return plan
        trace["router"] = "policy_phrase_naming_a_product"
        return QueryPlan(route="policy", requested_fields=[], operation="new_search")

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
        policy_phrase = re.search(self.policy_pattern, question.lower())
        context = self.context.build(question, state)
        policy_first = bool(policy_phrase) and not self.product_question(question, context)
        # Only a message that names no product skips the parser; one that names a product may
        # also ask for one ("recommend a kettle and explain returns").
        if policy_first and not self.product_anchored(question, context):
            trace.update(
                parser_skipped_for_policy=True,
                extracted={"route": "policy", "evidence": policy_phrase[0]},
                interpretation_attempts=[
                    {"status": "valid", "router": "store_policy_phrase_without_product"}
                ],
            )
            return QueryPlan(route="policy", requested_fields=[], operation="new_search")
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
            trace["extracted"] = extraction.model_dump()
            try:
                plan, notes = self.validate(extraction, question, state, context)
                trace["interpretation_attempts"].append({"status": "valid", "repairs": notes})
                trace["normalized_delta"] = plan.model_dump()
                trace["normalization_repairs"] = notes
                return self.policy_or_both(plan, trace) if policy_first else plan
            except (InterpretationError, NormalizationConflict) as error:
                conflicts = error.conflicts if isinstance(error, NormalizationConflict) else []
                trace["interpretation_attempts"].append(
                    {"status": "invalid", "error": str(error), "conflicts": conflicts}
                )
                if attempt:
                    raise InterpretationError(str(error)) from error
                payload = {
                    **payload,
                    "validation_errors": str(error),
                    "rejected_extraction": extraction.model_dump(),
                    "repair_instruction": REPAIR_INSTRUCTION,
                }
                if conflicts:
                    payload["normalization_conflicts"] = conflicts
        raise AssertionError("Unreachable bounded repair loop")

    def validate(
        self, extraction: Extraction, question: str, state: Conversation, context: dict
    ) -> tuple[QueryPlan, list[str]]:
        if extraction.route == "policy":
            plan = QueryPlan(route="policy", requested_fields=[], operation=extraction.operation)
            return plan, []
        check = ExtractionValidator(self, extraction, question, state, context)
        check.resolve_operation()
        check.resolve_category()
        brand = check.identity(extraction.brand, "brand")
        line = check.identity(extraction.product_line, "product_line")
        constraints = check.constraints(extraction.constraints)
        removals = check.removals(constraints)
        requested = check.requested()
        targets = check.targets()
        if check.errors:
            raise InterpretationError("; ".join(dict.fromkeys(check.errors)))
        plan = QueryPlan(
            route=extraction.route,
            intent=extraction.intent,
            operation=check.operation,
            follow_up=check.operation != "new_search",
            sub_category=check.category,
            product_type=extraction.product_type,
            brand=brand,
            product_line=line,
            constraints=constraints,
            requested_fields=requested,
            targets=targets,
            unsupported_product=extraction.unsupported_product,
            remove_constraints=removals,
        )
        if (
            self.normalization_mode == "conflict_retry"
            and not plan.requested_fields
            and check.operation == "new_search"
        ):
            # This existing presentation default is not a shopper requirement/conflict.
            plan.requested_fields = ["price_inr"]
        plan, canonical_notes = canonicalize(
            plan,
            question,
            self.catalogue,
            state.plan,
            report_only=self.normalization_mode == "conflict_retry",
        )
        notes = check.notes + canonical_notes
        self.mark_unsupported(plan, extraction, question, context, check.operation, notes)
        # State operations are application decisions; vocabulary guards may not reset them.
        plan.operation = check.operation
        plan.follow_up = check.operation != "new_search"
        ranked = plan.intent in {"cheapest", "most_expensive", "highest_rated"}
        if (
            check.operation == "new_search"
            and ranked
            and not re.search(RANKING_WORDS, question, re.I)
        ):
            # A new search ranks only when this message asks; earlier turns do not carry over.
            plan.intent = "lookup"
            notes.append("ranking_intent_without_current_evidence")
        if not plan.requested_fields and check.operation == "new_search":
            plan.requested_fields = ["price_inr"]
        # Compact duplicate conditions introduced by equivalent catalogue aliases.
        unique = {(c.field, c.op, str(c.value)): c for c in plan.constraints}
        plan.constraints = list(unique.values())
        return plan, notes

    def mark_unsupported(self, plan, extraction, question, context, operation, notes) -> None:
        """A model category counts only with shopper evidence; a named unsold class refuses."""
        anchored = self.product_anchored(question, context) or self.type_matches_category(
            extraction.product_type, plan.sub_category
        )
        unsold = extraction.not_sold_class != "none" and not context["explicit_categories"]
        if operation == "new_search" and (not anchored or unsold):
            plan.unsupported_product = True
            notes.append(f"unsold_or_unanchored_product:{extraction.not_sold_class}")

    @staticmethod
    def value_fields(value, specs) -> list[str]:
        return [
            field
            for field, spec in specs.items()
            if spec.get("type") in {"string", "list"}
            and any(normalise(v) == normalise(value) for v in spec.get("values", []))
        ]

    def description_only(self, text: str, category: str, specs: dict) -> bool:
        remaining = text.lower()
        pattern = self.catalogue.lexicon.category_patterns.get(category)
        if pattern:
            remaining = pattern.sub(" ", remaining)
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

    def modifier_only(self, text: str, category: str, specs: dict) -> bool:
        remaining = re.sub(MODIFIER_WORDS, " ", text, flags=re.I)
        return self.description_only(remaining, category, specs)
