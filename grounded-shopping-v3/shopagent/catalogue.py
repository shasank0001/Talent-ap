"""Data-derived vocabulary and exact operations. No language-pattern query rewriting."""

import json
import re
from collections import defaultdict

from rapidfuzz import fuzz, process

TOP = {
    "price_inr": "number",
    "mrp_inr": "number",
    "rating": "number",
    "review_count": "number",
    "stock_status": "string",
    "discount_inr": "number",
    "title": "string",
    "brand": "string",
    "product_id": "string",
}


def norm(v):
    return re.sub(r"[^a-z0-9]+", "", str(v).casefold())


def value(row, field):
    if field == "discount_inr":
        return row["mrp_inr"] - row["price_inr"]
    return row.get(field, row["attributes"].get(field))


def line_name(row):
    words = row["title"][len(row["brand"]) :].strip().split()
    n = (
        2
        if len(words) > 2
        and re.fullmatch(r"(?:\d+|[A-Z]\d+)", words[1])
        and words[2].lower() not in {"w", "l", "ml", "mm", "cm", "mah", "kg", "g"}
        else 1
    )
    return " ".join(words[:n])


def quote_present(quote, text):
    return bool(quote.strip()) and re.sub(r"\s+", " ", quote.casefold()).strip() in re.sub(
        r"\s+", " ", text.casefold()
    )


class Catalogue:
    def __init__(self, path):
        self.path = path
        self.rows = [
            json.loads(s) for s in (path / "catalogue.jsonl").read_text().splitlines() if s.strip()
        ]
        self.by_id = {r["product_id"]: r for r in self.rows}
        if len(self.rows) != len(self.by_id):
            raise ValueError("Duplicate IDs")
        self.categories = sorted({r["sub_category"] for r in self.rows})
        self.brands = sorted({r["brand"] for r in self.rows})
        self.fields = set(TOP) | {k for r in self.rows for k in r["attributes"]}
        self.identities = sorted({(r["brand"], line_name(r), r["sub_category"]) for r in self.rows})
        self.specs = {}
        for cat in self.categories:
            obs = defaultdict(list)
            for r in self.rows:
                if r["sub_category"] == cat:
                    for k, v in r["attributes"].items():
                        if v is not None:
                            obs[k].append(v)
            fields = {k: {"type": t} for k, t in TOP.items()}
            fields["stock_status"]["values"] = sorted({r["stock_status"] for r in self.rows}) + [
                "available"
            ]
            for k, vs in obs.items():
                first = vs[0]
                kind = (
                    "boolean"
                    if isinstance(first, bool)
                    else "number"
                    if isinstance(first, (int, float))
                    else "list"
                    if isinstance(first, list)
                    else "string"
                )
                spec = {"type": kind, "missing": "unknown"}
                if kind in {"string", "list"}:
                    spec["values"] = sorted(
                        {str(x) for v in vs for x in (v if isinstance(v, list) else [v])}
                    )
                if k == "fits_laptop_upto_in":
                    spec["meaning"] = (
                        "Maximum supported laptop diagonal in inches. To fit a laptop of X inches, this capacity must be >= X. A named-item fit question requests this value; do not filter away a negative answer."
                    )
                elif k.startswith("capacity_"):
                    spec["meaning"] = (
                        "Product capacity. Exact, minimum and maximum requirements use eq, gte and lte respectively."
                    )
                if k.endswith(("_l", "_ml", "_mm", "_cm", "_in", "_w", "_g", "_kg", "_mah")):
                    spec["unit"] = k.rsplit("_", 1)[1]
                fields[k] = spec
            self.specs[cat] = fields
        self.policy_text = (path / "policy.md").read_text()
        self.policy = {
            m[1]: {"heading": m[2], "text": m[3].strip()}
            for m in re.finditer(
                r"^### (\d+\.\d+) ([^\n]+)\n(.*?)(?=^## |^### |\Z)", self.policy_text, re.M | re.S
            )
        }

    def resolve(self, text, choices, threshold=85):
        if not text:
            return []
        exact = [s for s in choices if norm(s) == norm(text)]
        if exact:
            return exact
        matches = process.extract(text, choices, scorer=fuzz.ratio, processor=norm, limit=8)
        if not matches or matches[0][1] < threshold:
            return []
        return [m[0] for m in matches if m[1] >= matches[0][1] - 1]

    def discover(self, text):
        tokens = re.findall(r"[\w]+", text)
        spans = [
            " ".join(tokens[i : i + n]) for n in range(1, 5) for i in range(len(tokens) - n + 1)
        ]
        candidates = []
        for brand, line, cat in self.identities:
            score = max((fuzz.ratio(norm(line), norm(s)) for s in spans), default=0)
            if norm(brand) in norm(text):
                score += 10
            if score >= 80:
                candidates.append((score, {"brand": brand, "line": line, "category": cat}))
        candidates.sort(key=lambda x: x[0], reverse=True)
        return [v for _, v in candidates[:8]]

    def schema(self, category):
        cats = self.resolve(category, self.categories, 90)
        if len(cats) != 1:
            raise ValueError("Choose one exact category from available categories")
        return {
            "category": cats[0],
            "fields": self.specs[cats[0]],
            "unknown_fields": "Keep unsupported requested fields explicit; missing values are unknown, not false.",
        }

    def filter(self, query):
        pool = self.rows
        if query["category"]:
            cats = self.resolve(query["category"], self.categories, 90)
            if not cats:
                return [], {"unresolved_category": query["category"]}
            pool = [r for r in pool if r["sub_category"] in cats]
        resolution = {}
        for key, getter in [("brand", lambda r: r["brand"]), ("line", line_name)]:
            if query.get(key):
                choices = sorted({getter(r) for r in pool})
                resolved = self.resolve(query[key], choices, 84)
                resolution[key] = resolved
                if not resolved:
                    return [], {"unresolved_identity": {key: query[key]}}
                pool = [r for r in pool if getter(r) in resolved]
        if query.get("product_id"):
            pool = [r for r in pool if r["product_id"] == query["product_id"]]
        for f in query["filters"]:
            pool = [r for r in pool if self.matches(r, f)]
        return pool, {"resolved": resolution}

    @staticmethod
    def matches(row, f):
        actual = value(row, f["field"])
        wanted = f["value"]
        op = f["op"]
        if actual is None:
            return False
        if f["field"] == "stock_status" and wanted == "available":
            return (
                (actual in {"in_stock", "low_stock"})
                if op == "eq"
                else (actual not in {"in_stock", "low_stock"})
                if op == "ne"
                else False
            )
        if op in {"lt", "lte", "gt", "gte"}:
            if isinstance(actual, bool) or isinstance(wanted, bool):
                return False
            try:
                a, b = float(actual), float(wanted)
            except (ValueError, TypeError):
                return False
            return {"lt": a < b, "lte": a <= b, "gt": a > b, "gte": a >= b}[op]
        av = actual if isinstance(actual, list) else [actual]
        wv = wanted if isinstance(wanted, list) else [wanted]
        if isinstance(actual, bool):
            equal = isinstance(wanted, bool) and actual == wanted
        elif isinstance(actual, (int, float)) and not isinstance(wanted, bool):
            try:
                equal = float(actual) == float(wanted)
            except (TypeError, ValueError):
                equal = False
        else:
            equal = any(norm(a) == norm(w) for a in av for w in wv)
        return not equal if op == "ne" else equal
