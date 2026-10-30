"""Small, catalogue-derived context. No prices, stock or answer keys enter extraction."""

import re
from collections import defaultdict
from typing import Literal

from pydantic import Field, create_model
from rapidfuzz import fuzz

from .catalogue import Catalogue, normalise, product_line
from .normalization import category_hints
from .schema import Constraint, Conversation, Extraction, FieldRequest, ParsedTarget

TOP_FIELDS = {
    "price_inr": {"type": "number", "unit": "INR"},
    "mrp_inr": {"type": "number", "unit": "INR"},
    "stock_status": {
        "type": "string",
        "values": ["available", "in_stock", "low_stock", "out_of_stock"],
    },
    "rating": {"type": "number"},
    "review_count": {"type": "number"},
    "warranty_months": {"type": "number", "missing_means": "no brand warranty, policy 3.1"},
    "discount_inr": {"type": "number", "unit": "INR", "requested_only": True},
}

VALUE_ALIASES = {
    "material": {"steel": "stainless steel"},
    "gender": {
        "mens": "men",
        "men's": "men",
        "gents": "men",
        "ladies": "women",
        "women's": "women",
    },
    "puzzle_theme": {"animal": "animals"},
    "animal": {"teddy": "teddy bear"},
    "pen_type": {"ballpoint": "ball"},
    "stock_status": {
        "stock me ho": "available",
        "in stock": "available",
        "available ho": "available",
    },
    "connectivity": {"wireless": "bluetooth"},
}


class ContextBuilder:
    def __init__(self, catalogue: Catalogue):
        self.catalogue = catalogue
        self.specs: dict = {}
        self.identities = sorted(
            {(r["brand"], product_line(r), r["sub_category"]) for r in catalogue.rows}
        )
        for category in catalogue.sub_categories:
            values: dict[str, list] = defaultdict(list)
            for row in catalogue.rows:
                if row["sub_category"] != category:
                    continue
                for key, value in row["attributes"].items():
                    values[key].append(value)
            fields = {}
            for key, observed in values.items():
                example = observed[0]
                kind = (
                    "boolean"
                    if isinstance(example, bool)
                    else "number"
                    if isinstance(example, (int, float))
                    else "list"
                    if isinstance(example, list)
                    else "string"
                )
                spec = {"type": kind, "missing_means": "unknown"}
                if kind in {"string", "list"}:
                    unique = {
                        str(v)
                        for value in observed
                        for v in (value if isinstance(value, list) else [value])
                    }
                    spec["values"] = sorted(unique)
                elif kind == "boolean":
                    spec["values"] = [False, True]
                if key == "warranty_months":
                    spec["missing_means"] = "no brand warranty, policy 3.1"
                if key in VALUE_ALIASES:
                    aliases = {
                        phrase: value
                        for phrase, value in VALUE_ALIASES[key].items()
                        if value in spec.get("values", [])
                    }
                    if aliases:
                        spec["aliases"] = aliases
                fields[key] = spec
            self.specs[category] = fields

    @staticmethod
    def mentioned(name: str, question: str) -> bool:
        if not name:
            return False
        if len(normalise(name)) <= 4:
            return bool(re.search(r"\b" + re.escape(name) + r"\b", question, re.I))
        return normalise(name) in normalise(question)

    def build(self, question: str, state: Conversation) -> dict:
        explicit = category_hints(question)
        exact_names = [
            (b, line, category)
            for b, line, category in self.identities
            if self.mentioned(line, question)
        ]
        if explicit:
            exact_names = [v for v in exact_names if v[2] in explicit]
        categories = explicit or sorted({v[2] for v in exact_names})
        if not categories and state.plan and state.plan.sub_category in self.specs:
            categories = [state.plan.sub_category]
        selected = categories[:4]
        fields = dict(TOP_FIELDS)
        for category in selected:
            for name, spec in self.specs[category].items():
                if name not in fields:
                    fields[name] = spec
                elif "values" in spec:
                    fields[name] = {
                        **fields[name],
                        "values": sorted(
                            set(fields[name].get("values", [])) | set(spec["values"]), key=str
                        ),
                    }
        relevant = [v for v in self.identities if not selected or v[2] in selected]
        tokens = re.findall(r"[\w]+", question)
        spans = [
            " ".join(tokens[i : i + n]) for n in range(1, 4) for i in range(len(tokens) - n + 1)
        ]
        ranked = []
        for brand, line, category in relevant:
            score = max((fuzz.ratio(normalise(line), normalise(span)) for span in spans), default=0)
            if self.mentioned(brand, question):
                score += 8
            if score >= 78:
                ranked.append((score, brand, line, category))
        ranked.sort(reverse=True)
        candidates = [
            {"brand": b, "product_line": line, "sub_category": c} for _, b, line, c in ranked[:10]
        ]
        return {
            "explicit_categories": explicit,
            "allowed_categories": selected or self.catalogue.sub_categories,
            "category_fields": {c: self.specs[c] for c in selected},
            "fields": fields,
            "identity_candidates": candidates,
            "known_brands": sorted({b for b, _, c in relevant}),
            "unknown_rule": "Unknown names/values stay explicit; never substitute a known candidate just to obtain matches.",
        }

    @staticmethod
    def schema(context: dict) -> type[Extraction]:
        names = Literal[tuple(sorted(context["fields"]) + ["unknown"])]
        filters = create_model(
            "CurrentCategoryConstraint",
            __base__=Constraint,
            field=(names, ...),
            evidence=(str, Field(default="", max_length=160)),
        )
        requests = create_model(
            "CurrentCategoryFieldRequest", __base__=FieldRequest, field=(names, ...)
        )
        target = create_model(
            "CurrentCategoryTarget",
            __base__=ParsedTarget,
            constraints=(list[filters], Field(default_factory=list, max_length=12)),
        )
        categories = Literal[tuple(context["allowed_categories"] + [""])]
        return create_model(
            "CurrentTurnExtraction",
            __base__=Extraction,
            sub_category=(categories, ""),
            constraints=(list[filters], Field(default_factory=list, max_length=12)),
            remove_constraints=(list[requests], Field(default_factory=list, max_length=8)),
            requested_fields=(list[requests], Field(default_factory=list, max_length=8)),
            targets=(list[target], Field(default_factory=list, max_length=3)),
        )
