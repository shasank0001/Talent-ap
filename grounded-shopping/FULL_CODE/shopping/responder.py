"""Rewrite a verified answer as a natural reply without letting the model state facts.

The model sees the decided action and the verified facts, but must write product names and
values as placeholders ({P1}, {P1.price}). Code fills them from the catalogue and rejects any
reply that adds a number, brand or product ID of its own; the template text is the fallback.
"""

import re
from dataclasses import dataclass

from pydantic import BaseModel, Field

from .catalogue import Catalogue, field_value
from .llm import ModelError
from .prompts import REPLY_SYSTEM

PLACEHOLDER = re.compile(r"\{(P\d+(?:\.[a-z_]+)?|COUNT)\}")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
COUNT_CLAIM = re.compile(
    r"\b(\d+)\s+(?:[a-z]+\s+){0,3}?(?:products?|options?|variants?|items?|results?|matches)\b", re.I
)
MAX_REPLY_CHARS = 700
# Everyday Hindi function words written in Latin script; enough to pick the reply language.
HINGLISH = re.compile(
    r"\b(?:hai|hain|ka|ke|ki|kya|kitne|kitna|kitni|chahiye|dikhao|dikha|wala|wali|wale|"
    r"mein|me|se|aur|nahi|sabse|sasta|sasti|milega|batao|kaunsa|konsa|andar|tak|"
    r"kaise|kaisa|ho|hoon|mujhe|karo|kro|kuch|accha|chahie)\b",
    re.I,
)
STOCK_WORDS = {"in_stock": "in stock", "low_stock": "low stock", "out_of_stock": "out of stock"}


class Reply(BaseModel):
    reply: str = Field(max_length=MAX_REPLY_CHARS)


class ReplyRejected(ValueError):
    """The model's wording added something the verified facts do not support."""


def rupees(value: float) -> str:
    return f"₹{value:,.0f}" if float(value).is_integer() else f"₹{value:,.2f}"


def display_value(row: dict, field: str) -> str | None:
    if field == "price":
        return rupees(row["price_inr"])
    if field == "mrp":
        return rupees(row["mrp_inr"])
    if field == "discount":
        return rupees(row["mrp_inr"] - row["price_inr"])
    if field == "stock":
        return STOCK_WORDS.get(row["stock_status"], row["stock_status"])
    value = field_value(row, field)
    if value is None:
        return None
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(map(str, value))
    return str(value).replace("_", " ")


@dataclass
class ReplyFacts:
    """Everything the model may refer to, plus what the verifier allows in free text."""

    question: str
    action: str
    products: list[dict]
    policy: dict[str, str]
    match_count: int
    fields: list[str]
    situation: str = ""
    # Earlier shopper messages: the reply keeps the conversation's language after a tap.
    earlier: str = ""

    def payload(self) -> dict:
        return {
            "shopper_message": self.question,
            "decided_action": self.action,
            "reply_language": self.language(),
            "situation": self.situation,
            "matching_product_count": self.match_count,
            "products": [
                {
                    "ref": f"P{i}",
                    "title": row["title"],
                    "facts": {
                        f: display_value(row, f)
                        for f in ["price", "mrp", "discount", "stock", *self.fields]
                        if display_value(row, f) is not None
                    },
                }
                for i, row in enumerate(self.products, start=1)
            ],
            "policy_quotes": self.policy,
        }

    def language(self) -> str:
        recent = f"{self.earlier} {self.question}"
        return "Hinglish (Latin script)" if HINGLISH.search(recent) else "English"

    def product_numbers(self) -> list[str]:
        """Exact verified values of cited products: price, MRP, discount, numeric facts."""
        values = []
        for row in self.products:
            values += [row["price_inr"], row["mrp_inr"], row["mrp_inr"] - row["price_inr"]]
            values += [v for v in row["attributes"].values() if isinstance(v, (int, float))]
            values += [row["rating"]] if row.get("rating") is not None else []
        return [f"{v:g}" if isinstance(v, float) else str(v) for v in values if v is not True]

    def allowed_numbers(self) -> set[str]:
        sources = [
            self.question,
            self.situation,
            *self.policy.values(),
            *self.policy,
            str(self.match_count),
            *self.product_numbers(),
        ]
        return {n.replace(",", "") for text in sources for n in NUMBER.findall(text)}


class Responder:
    def __init__(self, catalogue: Catalogue, model):
        self.catalogue = catalogue
        self.model = model
        self.brands = {b.lower() for b in catalogue.brands}

    def write(self, facts: ReplyFacts) -> str:
        """Return the natural reply, or raise ReplyRejected / ModelError for the fallback."""
        draft = self.model.structured(REPLY_SYSTEM, facts.payload(), Reply).reply.strip()
        self.check(draft, facts)
        return self.fill(draft, facts)

    def check(self, draft: str, facts: ReplyFacts) -> None:
        if not draft:
            raise ReplyRejected("empty reply")
        for token in PLACEHOLDER.findall(draft):
            if token != "COUNT" and self.resolve(token, facts) is None:
                raise ReplyRejected(f"unknown placeholder {token}")
        free_text = PLACEHOLDER.sub(" ", draft)
        if re.search(r"[{}]", free_text):
            raise ReplyRejected("malformed placeholder")
        if re.search(r"\bsku-", free_text, re.I):
            raise ReplyRejected("product IDs must come from cards, not prose")
        counted = {int(n) for n in NUMBER.findall(facts.situation) if n.isdigit()}
        for claimed in COUNT_CLAIM.findall(free_text):
            # Counts are either the match total or ones code computed into the situation.
            if int(claimed) != facts.match_count and int(claimed) not in counted:
                raise ReplyRejected(f"claims {claimed} matches; there are {facts.match_count}")
        allowed = facts.allowed_numbers()
        stray = [n for n in NUMBER.findall(free_text) if n.replace(",", "") not in allowed]
        if stray:
            raise ReplyRejected(f"unsupported numbers {stray}")
        cited = {row["brand"].lower() for row in facts.products}
        named = {
            b for b in self.brands if re.search(r"\b" + re.escape(b) + r"\b", free_text.lower())
        }
        if named - cited:
            raise ReplyRejected(f"mentions uncited brands {sorted(named - cited)}")
        if facts.action == "clarify" and "?" not in free_text:
            raise ReplyRejected("a clarification must ask a question")

    @staticmethod
    def resolve(token: str, facts: ReplyFacts) -> str | None:
        ref, _, field = token.partition(".")
        index = int(ref[1:]) - 1
        if not 0 <= index < len(facts.products):
            return None
        row = facts.products[index]
        return row["title"] if not field else display_value(row, field)

    def fill(self, draft: str, facts: ReplyFacts) -> str:
        def replace(match: re.Match) -> str:
            token = match[1]
            if token == "COUNT":
                return str(facts.match_count)
            return self.resolve(token, facts) or ""

        return collapse_repeated_names(PLACEHOLDER.sub(replace, draft), facts.products)


def collapse_repeated_names(text: str, products: list[dict]) -> str:
    """Drop a name fragment the model typed right before the filled-in full title."""
    for row in products:
        words = row["title"].split()
        for size in range(len(words) - 1, 1, -1):
            prefix = re.escape(" ".join(words[:size]))
            text = re.sub(prefix + r"\s+(?=" + re.escape(row["title"]) + ")", "", text)
    return text


def natural_or_template(
    responder: Responder, facts: ReplyFacts, template: str
) -> tuple[str, str, str]:
    """(text, source, note): a verified natural reply, or the exact template when rejected."""
    try:
        return responder.write(facts), "model_verified", ""
    except (ReplyRejected, ModelError) as exc:
        return template, "template_fallback", f"{type(exc).__name__}: {exc}"
