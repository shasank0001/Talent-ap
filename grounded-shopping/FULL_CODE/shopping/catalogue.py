"""Entity resolution discovers candidates; exact filters establish membership."""

import json
import re
from collections import defaultdict
from pathlib import Path

from rapidfuzz import fuzz, process

from .lexicon import Lexicon
from .schema import Constraint, QueryPlan, Target

TOP_LEVEL_FILTERS = (
    "product_id",
    "price_inr",
    "mrp_inr",
    "stock_status",
    "rating",
    "review_count",
    "brand",
    "sub_category",
)


def normalise(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def name_spelling(value: str) -> str:
    """Conservative transliteration equivalences; retain all collisions as candidates."""
    return normalise(value).replace("ique", "ic").replace("oo", "u").replace("aa", "a")


def product_line(row: dict) -> str:
    """Extract a search key, never an identity: only product_id identifies a SKU."""
    title = row["title"]
    tail = title[len(row["brand"]) :].strip()
    words = tail.split()
    line = words[:1]
    # Product-line numeric suffixes precede a product noun, not a unit.
    if (
        len(words) > 2
        and re.fullmatch(r"(?:\d+|[A-Z]\d+)", words[1])
        and words[2].lower() not in {"w", "l", "ml", "mm", "cm", "mah", "kg", "g"}
    ):
        line.append(words[1])
    return " ".join(line)


def value_kind(value) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    return "list" if isinstance(value, list) else "string"


def field_value(row: dict, field: str):
    if field == "discount_inr":
        return row["mrp_inr"] - row["price_inr"]
    return row.get(field, row["attributes"].get(field))


class Catalogue:
    def __init__(self, data_dir: Path):
        self.rows = [
            json.loads(line)
            for line in (data_dir / "catalogue.jsonl").read_text().splitlines()
            if line.strip()
        ]
        self.by_id = {row["product_id"]: row for row in self.rows}
        if len(self.by_id) != len(self.rows):
            raise ValueError("Catalogue contains duplicate product IDs")
        self.brands = sorted({r["brand"] for r in self.rows})
        self.sub_categories = sorted({r["sub_category"] for r in self.rows})
        self.lines = sorted({product_line(r) for r in self.rows})
        self.attribute_keys = sorted({k for r in self.rows for k in r["attributes"]})
        self.fields_by_category: dict[str, set[str]] = defaultdict(set)
        for row in self.rows:
            self.fields_by_category[row["sub_category"]].update(row["attributes"])
        self.lexicon = Lexicon(self.rows)
        self.filterable = {*self.attribute_keys, *TOP_LEVEL_FILTERS}
        self.field_types: dict[str, set[str]] = defaultdict(set)
        # category -> lowercase value -> (fields holding it, catalogue spelling)
        self.value_index: dict[str, dict[str, tuple[list[str], str]]] = defaultdict(dict)
        for row in self.rows:
            for key, value in row["attributes"].items():
                self.field_types[key].add(value_kind(value))
                self._index_values(row["sub_category"], key, value)
        self._index_aliases()
        self.colours = sorted(
            {r["attributes"]["colour"] for r in self.rows if "colour" in r["attributes"]}
        )

    def _index_values(self, category: str, field: str, value) -> None:
        for item in value if isinstance(value, list) else [value]:
            short = len(item) < 4 if isinstance(item, str) else True
            # Short values are indexed only when unambiguous: colours and acronyms (TPE, PVC).
            if not isinstance(item, str) or (short and field != "colour" and not item.isupper()):
                continue
            fields, _ = self.value_index[category].setdefault(item.lower(), ([], item))
            if field not in fields:
                fields.append(field)

    def _index_aliases(self) -> None:
        aliases = self.lexicon.glossary["value_aliases"]
        for values in self.value_index.values():
            for field, mapping in aliases.items():
                for phrase, canonical in mapping.items():
                    target = values.get(canonical.lower())
                    if target and target[0] == [field] and phrase not in values:
                        values[phrase] = target

    @staticmethod
    def resolve(value: str, choices: list[str], threshold: float = 85) -> list[str]:
        """Preserve tied fuzzy identities rather than choosing one arbitrarily."""
        if not value:
            return []
        key = normalise(value)
        exact = [c for c in choices if normalise(c) == key]
        if exact:
            return exact
        spelling = [
            c for c in choices if len(key) >= 4 and name_spelling(c) == name_spelling(value)
        ]
        if spelling:
            return spelling
        # A base line can legitimately refer to several numbered versions.
        base = [c for c in choices if re.sub(r"\d+", "", normalise(c)) == key]
        if base:
            return base
        matches = process.extract(value, choices, scorer=fuzz.ratio, processor=normalise, limit=5)
        if not matches or matches[0][1] < threshold:
            return []
        return [m[0] for m in matches if m[1] >= matches[0][1] - 1]

    def vocabulary(self) -> str:
        return json.dumps(
            {
                "sub_categories": self.sub_categories,
                "brands": self.brands,
                "attribute_keys": self.attribute_keys,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )

    def search(
        self, plan: QueryPlan, target: Target | None = None, within_ids: list[str] | None = None
    ) -> tuple[list[dict], dict]:
        """Filter the full catalogue, never merely a similarity top-k pool."""
        trace: dict = {"errors": [], "resolved": {}}
        if plan.unsupported_product:
            trace["errors"].append("unsupported_product_type")
            return [], trace
        pool = (
            self.rows
            if within_ids is None
            else [self.by_id[p] for p in within_ids if p in self.by_id]
        )
        if plan.sub_category:
            cats = self.resolve(plan.sub_category, self.sub_categories, 90)
            trace["resolved"]["sub_category"] = cats
            if not cats:
                trace["errors"].append("unresolved_sub_category")
                return [], trace
            pool = [r for r in pool if r["sub_category"] in cats]
        for field, value in [
            ("brand", target.brand if target and target.brand else plan.brand),
            (
                "product_line",
                target.product_line if target and target.product_line else plan.product_line,
            ),
        ]:
            if not value:
                continue
            choices = sorted({r["brand"] if field == "brand" else product_line(r) for r in pool})
            resolved = self.resolve(value, choices, 82 if field == "brand" else 84)
            trace["resolved"][field] = resolved
            if not resolved:
                trace["errors"].append(f"unresolved_{field}")
                return [], trace
            pool = [
                r for r in pool if (r["brand"] if field == "brand" else product_line(r)) in resolved
            ]
        constraints = list(plan.constraints)
        if target:
            overridden = {c.field for c in target.constraints}
            constraints = [c for c in constraints if c.field not in overridden]
            constraints.extend(target.constraints)
        for constraint in constraints:
            if constraint.field not in self.filterable:
                trace["errors"].append(f"unsupported_filter:{constraint.field}")
                return [], trace
            pool = [r for r in pool if self.matches(r, constraint)]
        trace["match_count"] = len(pool)
        return sorted(pool, key=lambda r: r["product_id"]), trace

    @classmethod
    def matches(cls, row: dict, c: Constraint) -> bool:
        if c.op in {"ne", "not_in"}:
            # Exclusions need a known value: an unlisted material is not proof of "not PVC".
            if field_value(row, c.field) is None:
                return False
            positive = c.model_copy(update={"op": "in" if c.op == "not_in" else "eq"})
            return not cls.matches(row, positive)
        value = field_value(row, c.field)
        if value is None:
            return False
        wanted = c.value
        if c.field == "stock_status" and wanted == "available":
            return value in {"in_stock", "low_stock"}
        if c.op in {"lt", "lte", "gt", "gte"}:
            return compare_numbers(value, wanted, c.op)
        if c.op == "in":
            actual = value if isinstance(value, list) else [value]
            return isinstance(wanted, list) and any(
                normalise(v) == normalise(w) for v in actual for w in wanted
            )
        return equal_values(value, wanted)


def compare_numbers(value, wanted, op: str) -> bool:
    if isinstance(value, bool) or isinstance(wanted, bool):
        return False
    try:
        a, b = float(value), float(wanted)
    except (ValueError, TypeError):
        return False
    return {"lt": a < b, "lte": a <= b, "gt": a > b, "gte": a >= b}[op]


def equal_values(value, wanted) -> bool:
    if isinstance(value, list):
        return any(normalise(v) == normalise(wanted) for v in value)
    if isinstance(value, bool):
        return isinstance(wanted, bool) and value == wanted
    if isinstance(value, (int, float)) and isinstance(wanted, (int, float)):
        return value == wanted
    if isinstance(value, (int, float)) and isinstance(wanted, str):
        try:
            return value == float(wanted)
        except ValueError:
            return False
    # Equality is whole-value equality; cotton never matches cotton blend.
    return normalise(value) == normalise(wanted)
