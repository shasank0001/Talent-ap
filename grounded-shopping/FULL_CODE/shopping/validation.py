"""Validate one model extraction against the shopper's words, the category schema and state.

Every accepted slot needs current-question evidence or must already be in accepted state.
Errors are collected so a single repair call can address all of them at once.
"""

import re
import unicodedata
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from .catalogue import name_spelling, normalise
from .context import VALUE_ALIASES
from .lexicon import term_pattern
from .schema import Constraint, Conversation, Extraction, Mention, Target

ELLIPTICAL_REPLY = r"\b(?:inme|inmein|in these|among these|those|these|wali|wala|wale)\b"
REMOVAL_REQUEST = r"remove|without|no .*limit|hata|forget|drop|clear"
STOCK_REQUIREMENT = r"jo stock|stock me ho|available ho|only.*in stock"
UNITLESS_BUDGET = (
    r"(?:under|below|up to)\s*(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)(k)?\b"
    r"|\b(\d+(?:\.\d+)?)(k)?\s*(?:ke andar|se kam|tak|ke niche)"
)
MEASUREMENT_WORD = (
    r"\b(?:mm|cm|ml|mah|litres?|liters?|watt|watts|kg|inch|inches|thickness|capacity|weight)\b"
)
RANKING_INTENTS = {"browse", "cheapest", "most_expensive", "compare"}


def source_present(evidence: str, text: str) -> bool:
    def fold(s):
        return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s).casefold()).strip()

    return bool(evidence.strip()) and fold(evidence) in fold(text)


@dataclass
class ExtractionValidator:
    """Holds one turn's evidence; `errors` trigger repair, `notes` record accepted repairs."""

    interpreter: object
    extraction: Extraction
    question: str
    state: Conversation
    context: dict
    errors: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    operation: str = "new_search"
    category: str = ""
    specs: dict = field(default_factory=dict)

    @property
    def lexicon(self):
        return self.interpreter.catalogue.lexicon

    def resolve_operation(self) -> None:
        explicit = self.context["explicit_categories"]
        plan = self.state.plan
        operation = self.extraction.operation if plan else "new_search"
        if plan and len(explicit) == 1 and explicit[0] != plan.sub_category:
            operation = "new_search"
        elif plan and not explicit and re.search(ELLIPTICAL_REPLY, self.question, re.I):
            operation = "resolve_variant" if self.state.pending_ids else "refine_search"
            self.notes.append("elliptical_reply_retains_active_search")
        if operation == "resolve_variant" and not self.state.pending_ids:
            operation = "refine_search" if plan else "new_search"
        self.operation = operation

    def resolve_category(self) -> None:
        explicit = self.context["explicit_categories"]
        plan = self.state.plan
        category = explicit[0] if len(explicit) == 1 else self.extraction.sub_category
        if not category and self.operation != "new_search" and plan:
            category = plan.sub_category
        if not category and len(self.context["allowed_categories"]) == 1:
            category = self.context["allowed_categories"][0]
        if plan and not explicit and self.modifier_only_turn(plan.sub_category):
            self.operation = "resolve_variant" if self.state.pending_ids else "refine_search"
            category = plan.sub_category
            self.notes.append("field_only_turn_retains_active_search")
        self.category = category
        self.specs = {**self.context["fields"], **self.interpreter.context.specs.get(category, {})}

    def modifier_only_turn(self, category: str) -> bool:
        specs = {**self.context["fields"], **self.interpreter.context.specs.get(category, {})}
        return self.interpreter.modifier_only(self.question, category, specs)

    def identity(self, mention: Mention, kind: str) -> str:
        if not mention.text:
            return ""
        if not source_present(mention.evidence, self.question):
            old = getattr(self.state.plan, kind) if self.state.plan else ""
            if old and normalise(mention.text) == normalise(old):
                self.notes.append(f"ignored_repeated_old_identity:{kind}")
            else:
                self.errors.append(f"{kind} needs a verbatim current-question evidence phrase")
            return ""
        text = mention.text
        if normalise(text) not in normalise(mention.evidence):
            return self.source_spelling(mention, kind)
        if self.interpreter.description_only(text, self.category, self.specs):
            if re.search(r"\bbrand\b|model name", mention.evidence, re.I):
                self.errors.append(
                    f"The explicitly named {kind} is ambiguous with a product descriptor"
                )
                return text
            self.notes.append(f"description_is_not_an_identity:{kind}")
            return ""
        return text

    def source_spelling(self, mention: Mention, kind: str) -> str:
        """Keep the shopper's spelling when the model normalised a name."""
        words = re.findall(r"[\w]+", mention.evidence)
        spans = [" ".join(words[i : i + n]) for n in range(1, 4) for i in range(len(words) - n + 1)]
        closest = max(
            spans, key=lambda s: fuzz.ratio(normalise(s), normalise(mention.text)), default=""
        )
        if fuzz.ratio(normalise(closest), normalise(mention.text)) >= 85 or (
            kind == "brand" and name_spelling(closest) == name_spelling(mention.text)
        ):
            self.notes.append(f"preserved_source_spelling:{kind}")
            return closest
        self.errors.append(
            f"{kind} must preserve the shopper's spelling, not substitute "
            f"{mention.text!r} for {mention.evidence!r}"
        )
        return ""

    def budget_from_source(self, c: Constraint) -> None:
        """Unitless budget phrases fix the field and full number, even if the model erred."""
        budget = re.search(UNITLESS_BUDGET, c.evidence, re.I)
        if not budget or re.search(MEASUREMENT_WORD, c.evidence, re.I):
            return
        if not source_present(c.evidence, self.question):
            return
        c.field = "price_inr"
        c.value = float(budget[1] or budget[3]) * (1000 if budget[2] or budget[4] else 1)
        c.op = "lte" if re.search(r"up to|\btak\b", budget[0], re.I) else "lt"
        self.notes.append("budget_field_and_value_derived_from_source")

    def already_accepted(self, c: Constraint) -> bool:
        old = self.state.plan.constraints if self.state.plan else []
        return any(c.field == p.field and c.value == p.value and c.op == p.op for p in old)

    def constraint(self, original: Constraint) -> Constraint | None:
        c = original.model_copy(deep=True)
        if c.op == "in" and not isinstance(c.value, list):
            c.op = "contains" if self.specs.get(c.field, {}).get("type") == "list" else "eq"
            self.notes.append(f"canonicalized_single_member_operator:{c.field}")
        if c.value in ("", None, []):
            self.notes.append(f"dropped_empty_constraint:{c.field}")
            return None
        self.budget_from_source(c)
        if self.operation != "new_search" and self.already_accepted(c):
            self.notes.append(f"ignored_unchanged_stored_constraint:{c.field}")
            return None
        if not source_present(c.evidence, self.question):
            # Unquoted slots are model additions, not shopper requirements: drop, never filter.
            kind = "ignored_repeated_old_constraint" if self.already_accepted(c) else "dropped"
            self.notes.append(f"{kind}:{c.field}")
            return None
        if c.field == "unknown":
            c.field = "unlisted_requirement:" + c.evidence
            return c
        spec = self.specs.get(c.field)
        if spec is None or spec.get("requested_only"):
            self.errors.append(
                f"{c.field} is not a filter for {self.category}; "
                "select an applicable field or unknown"
            )
            return None
        if self.requested_not_filter(c, spec):
            self.notes.append(f"requested_feature_is_not_a_filter:{c.field}")
            return None
        checks = {"boolean": self.check_boolean, "number": self.check_number}
        check = checks.get(spec["type"], self.check_values)
        return check(c)

    def requested_not_filter(self, c: Constraint, spec: dict) -> bool:
        """A yes/no or stock question about one item asks for the value; it does not filter."""
        asked = any(item.field == c.field for item in self.extraction.requested_fields)
        boolean_like = spec["type"] == "boolean" or c.field == "stock_status"
        return (
            boolean_like
            and self.extraction.intent == "lookup"
            and asked
            and not re.search(STOCK_REQUIREMENT, self.question, re.I)
        )

    def check_boolean(self, c: Constraint) -> Constraint | None:
        if isinstance(c.value, str) and c.value.lower() in {"true", "false"}:
            c.value = c.value.lower() == "true"
        if not isinstance(c.value, bool):
            # IPX7 is a rating value, not a boolean resistance claim.
            possible = self.interpreter.value_fields(c.value, self.specs)
            if len(possible) != 1:
                self.notes.append(f"dropped_non_boolean_value:{c.field}")
                return None
            c.field = possible[0]
            self.notes.append("relocated_value_to_matching_category_field")
            return self.check_values(c)
        pattern = self.lexicon.field_patterns.get(c.field)
        evidence = c.evidence.lower()
        named = normalise(c.field.replace("_", " ")) in normalise(c.evidence) or bool(
            pattern and pattern.search(evidence)
        )
        negative = bool(re.search(term_pattern(self.lexicon.terms("negation_terms")), evidence))
        if not named or (c.value is False and not negative):
            # A feature the shopper never named is a model assumption, not a requirement.
            self.notes.append(f"dropped_unnamed_feature:{c.field}")
            return None
        return c

    def check_number(self, c: Constraint) -> Constraint | None:
        try:
            if isinstance(c.value, bool):
                raise ValueError("boolean is not a measurement")
            c.value = float(c.value)
        except (ValueError, TypeError):
            self.notes.append(f"dropped_non_numeric_value:{c.field}")
            return None
        numbers = [float(v) for v in re.findall(r"\d+(?:\.\d+)?", c.evidence)]
        if not numbers:
            self.notes.append(f"dropped_number_without_source:{c.field}")
            return None
        thousands = [n * 1000 for n in numbers if re.search(r"\d\s*k\b", c.evidence, re.I)]
        if not any(abs(c.value - n) < 1e-6 for n in numbers + thousands):
            self.errors.append(
                f"Numeric filter {c.field}={c.value} is not supported by {c.evidence!r}"
            )
            return None
        return c

    def value_quoted(self, field_name: str, value, evidence: str) -> bool:
        text = str(value)
        if len(text) <= 2:
            literal = bool(re.search(r"\b" + re.escape(text) + r"\b", evidence, re.I))
        else:
            literal = normalise(value) in normalise(evidence)
        alias = any(
            normalise(value) == normalise(canonical) and source_present(phrase, evidence)
            for phrase, canonical in VALUE_ALIASES.get(field_name, {}).items()
        )
        age_size = (
            field_name == "sizes"
            and bool(re.search(r"\d+\s*-\s*\d+\s*(?:saal|years?|y)\b", evidence, re.I))
            and re.sub(r"\D", "", text) == re.sub(r"\D", "", evidence)
        )
        return literal or alias or age_size

    def check_values(self, c: Constraint) -> Constraint | None:
        raw = c.value if isinstance(c.value, list) else [c.value]
        if not all(self.value_quoted(c.field, value, c.evidence) for value in raw):
            self.notes.append(f"dropped_unquoted_value:{c.field}")
            return None
        if c.field == "stock_status":
            return c
        canonical = {normalise(v) for v in self.specs.get(c.field, {}).get("values", [])}
        for value in raw:
            if normalise(value) in canonical:
                continue
            other = self.interpreter.value_fields(value, self.specs)
            if len(raw) == 1 and len(other) == 1 and other[0] != c.field:
                self.notes.append(f"relocated:{c.field}->{other[0]}")
                c.field = other[0]
                break
            # An explicitly unknown value remains a real requirement: no silent widening.
            if normalise(str(value)) not in normalise(c.evidence):
                self.errors.append(
                    f"Value {value!r} is neither a known {c.field} nor quoted by the shopper"
                )
        return c

    def constraints(self, items: list[Constraint]) -> list[Constraint]:
        return [value for c in items if (value := self.constraint(c)) is not None]

    def removals(self, accepted: list[Constraint]) -> list[str]:
        removed = []
        for item in self.extraction.remove_constraints:
            if any(c.field == item.field for c in accepted):
                self.notes.append(f"replacement_already_updates:{item.field}")
            elif source_present(item.evidence, self.question) and re.search(
                REMOVAL_REQUEST, self.question, re.I
            ):
                removed.append(item.field)
            else:
                self.errors.append(
                    "Removing a constraint requires an explicit current-turn removal request"
                )
        return removed

    def requested(self) -> list[str]:
        fields = []
        for item in self.extraction.requested_fields:
            if source_present(item.evidence, self.question):
                unknown = item.field == "unknown"
                fields.append("unlisted_information:" + item.evidence if unknown else item.field)
            elif item.field == "price_inr" and self.extraction.intent in RANKING_INTENTS:
                fields.append(item.field)
            elif self.state.plan and item.field in self.state.plan.requested_fields:
                self.notes.append("retained_previous_requested_fields")
            else:
                self.notes.append(f"dropped_unquoted_request:{item.field}")
        return list(dict.fromkeys(fields))

    def targets(self) -> list[Target]:
        return [
            Target(
                brand=self.identity(t.brand, "brand"),
                product_line=self.identity(t.product_line, "product_line"),
                constraints=self.constraints(t.constraints),
            )
            for t in self.extraction.targets
        ]
