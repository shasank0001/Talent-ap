"""Shop-assistant behaviour for the web chat: ask one useful question, recommend with reasons.

Everything here is computed from catalogue records. The model only words the result; code
chooses which question to ask, which options exist (with real counts), which products to
highlight and why, and which requirement to relax when nothing matches.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass, field

from .catalogue import Catalogue, field_value
from .lexicon import load_glossary, term_pattern
from .schema import QueryPlan
from .situations import words

ENOUGH_RESULTS = 8
MAX_QUESTIONS = 2
MAX_SHOWN = 5
MIN_REVIEWS = 10
# Questions a shop assistant asks first; anything else is ordered by how well it splits.
HUMAN_ORDER = ["gender", "price_inr"]
SKIP_FIELDS = {"colour", "stock_status", "product_id", "brand", "sub_category"}


@dataclass
class SearchState:
    """What has been asked during one product search; reset when the search changes."""

    key: str = ""
    asked: set[str] = field(default_factory=set)
    questions: int = 0
    quiet: bool = False


@dataclass
class Question:
    field: str
    prompt: str
    options: list[dict]


def rupee_limit(value: float) -> int:
    return int(-(-value // 100) * 100)


class ShoppingGuide:
    def __init__(self, catalogue: Catalogue):
        self.catalogue = catalogue
        glossary = load_glossary()
        self.recipients = {
            gender: re.compile(term_pattern(terms))
            for gender, terms in glossary["recipient_terms"].items()
        }
        self.show_all = re.compile(term_pattern(glossary["show_all_terms"]))

    def recipient(self, text: str) -> str:
        low = text.lower()
        return next((g for g, pattern in self.recipients.items() if pattern.search(low)), "")

    def wants_everything(self, text: str) -> bool:
        return bool(self.show_all.search(text.lower()))

    def question(self, rows: list[dict], plan: QueryPlan, state: SearchState) -> Question | None:
        if state.quiet or len(rows) <= ENOUGH_RESULTS or state.questions >= MAX_QUESTIONS:
            return None
        known = {c.field for c in plan.constraints} | state.asked | SKIP_FIELDS
        candidates = [f for f in self.splitting_fields(rows) if f not in known]
        for preferred in HUMAN_ORDER:
            if preferred == "price_inr" and preferred not in known:
                return self.budget_question(rows)
            if preferred in candidates:
                return self.field_question(preferred, rows)
        return self.field_question(candidates[0], rows) if candidates else None

    def splitting_fields(self, rows: list[dict]) -> list[str]:
        """Categorical fields most rows have, with 2-6 values, best splitters first."""
        scored = []
        for name in sorted({k for r in rows for k in r["attributes"]}):
            values = [field_value(r, name) for r in rows]
            known = [v for v in values if isinstance(v, (str, bool))]
            counts = Counter(known)
            if len(known) < 0.7 * len(rows) or not 2 <= len(counts) <= 6:
                continue
            entropy = -sum((n / len(known)) * math.log(n / len(known)) for n in counts.values())
            scored.append((entropy / math.log(len(counts)) * len(known) / len(rows), name))
        return [name for _, name in sorted(scored, reverse=True)]

    def field_question(self, name: str, rows: list[dict]) -> Question:
        counts = Counter(field_value(r, name) for r in rows if field_value(r, name) is not None)
        options = [
            {
                "label": f"{self.value_label(value)} · {n}",
                "message": f"{self.value_label(value)}",
                "product_id": "",
                "adjust": {"kind": "refine", "field": name, "op": "eq", "value": value},
            }
            for value, n in counts.most_common(5)
        ]
        prompt = "who it is for" if name == "gender" else f"which {words(name)} they prefer"
        return Question(name, prompt, [*options, self.any_option(name)])

    def budget_question(self, rows: list[dict]) -> Question | None:
        prices = sorted(r["price_inr"] for r in rows)
        limits = []
        for share in (0.33, 0.66):
            limit = rupee_limit(prices[int(len(prices) * share)])
            if limit > prices[0] and limit not in limits:
                limits.append(limit)
        if not limits:
            return None
        options = [
            {
                "label": f"Under ₹{limit:,} · {sum(p <= limit for p in prices)}",
                "message": f"under {limit}",
                "product_id": "",
                "adjust": {"kind": "refine", "field": "price_inr", "op": "lte", "value": limit},
            }
            for limit in limits
        ]
        return Question(
            "price_inr", "what budget they have in mind", [*options, self.any_option("price_inr")]
        )

    @staticmethod
    def any_option(name: str) -> dict:
        """Keeps the same search (relaxing an unset field changes nothing) and stops asking."""
        return {
            "label": "Doesn't matter",
            "message": "koi bhi chalega",
            "product_id": "",
            "adjust": {"kind": "relax", "field": name},
        }

    @staticmethod
    def value_label(value) -> str:
        if isinstance(value, bool):
            return "Yes" if value else "No"
        return str(value)[:1].upper() + str(value)[1:]

    def curate(self, rows: list[dict]) -> tuple[list[dict], dict[str, str]]:
        """Up to five products: reasoned picks first, then the cheapest in-stock ones."""
        orderable = [r for r in rows if r["stock_status"] != "out_of_stock"] or rows
        reasons: dict[str, str] = {}
        rated = [
            r for r in orderable if r.get("rating") and r.get("review_count", 0) >= MIN_REVIEWS
        ]
        if rated:
            best = max(rated, key=lambda r: (r["rating"], r["review_count"]))
            reasons[best["product_id"]] = "best rated"
        cheapest = min(orderable, key=lambda r: (r["price_inr"], r["product_id"]))
        reasons.setdefault(cheapest["product_id"], "lowest price")
        deals = [r for r in orderable if r["mrp_inr"] > r["price_inr"]]
        if deals:
            deal = max(deals, key=lambda r: (r["mrp_inr"] - r["price_inr"]) / r["mrp_inr"])
            reasons.setdefault(deal["product_id"], "biggest discount")
        picked = [self.catalogue.by_id[pid] for pid in reasons]
        rest = sorted(
            (r for r in rows if r["product_id"] not in reasons),
            key=lambda r: (r["stock_status"] == "out_of_stock", r["price_inr"], r["product_id"]),
        )
        return [*picked, *rest][:MAX_SHOWN], reasons

    def alternatives(self, plan: QueryPlan) -> list[dict]:
        """For a no-match search: what dropping each single requirement would return."""
        options = []
        for constraint in plan.constraints:
            if constraint.field in {"product_id"} or ":" in constraint.field:
                continue
            relaxed = plan.model_copy(deep=True)
            relaxed.constraints = [c for c in relaxed.constraints if c.field != constraint.field]
            matches, _ = self.catalogue.search(relaxed)
            if matches:
                options.append(
                    {
                        "label": f"Without {words(constraint.field)} · {len(matches)}",
                        "message": f"{words(constraint.field)} hata do",
                        "product_id": "",
                        "adjust": {"kind": "relax", "field": constraint.field},
                        "count": len(matches),
                        "field": constraint.field,
                    }
                )
        options.sort(key=lambda o: -o["count"])
        return options[:3]


def situation(question: Question | None, reasons: dict, note: str) -> str:
    """What the reply should say, in code-chosen words, with products as placeholders."""
    picks = list(reasons.values())
    parts = [note] if note else []
    parts.append("{COUNT} products match.")
    if picks:
        highlights = " and ".join(f"{{P{i}}} as the {r}" for i, r in enumerate(picks[:2], 1))
        parts.append(f"In one short sentence, recommend {highlights}.")
    if question:
        parts.append(
            f"Then ask ONE short, friendly question about {question.prompt}. "
            "The options are shown as buttons, so do not list them."
        )
    else:
        parts.append("Do not ask any question; the shopper can browse the list below.")
    return " ".join(parts)


def plain_reply(total: int, question: Question | None, hinglish: bool) -> str:
    """Code-written fallback when the model's wording fails verification."""
    if question is None:
        asks = ""
    elif question.field == "gender":
        asks = "Kiske liye chahiye?" if hinglish else "Who is it for?"
    elif question.field == "price_inr":
        asks = "Budget kitna rakhein?" if hinglish else "What budget do you have in mind?"
    else:
        name = words(question.field)
        asks = f"{name} mein koi preference?" if hinglish else f"Any preference for {name}?"
    lead = (
        f"{total} options mil gaye — kuch acche picks neeche hain."
        if hinglish
        else f"{total} options match — a few good picks are below."
    )
    return f"{lead} {asks}".strip()


def plain_alternatives(hinglish: bool) -> str:
    if hinglish:
        return "Sab requirements ke saath kuch nahi mila. Koi ek requirement hata dein?"
    return "Nothing matches all of that. Shall I drop one requirement?"


def alternatives_situation(options: list[dict]) -> str:
    offers = "; ".join(f"without {words(o['field'])} there are {o['count']}" for o in options)
    return (
        "Nothing matches every requirement. Say so kindly, then offer the closest options: "
        f"{offers}. Ask which requirement they are happy to drop."
    )
