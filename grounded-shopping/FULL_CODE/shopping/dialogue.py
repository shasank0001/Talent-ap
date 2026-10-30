"""Conversational follow-ups for the web chat: greet, help, and ask back instead of refusing.

The engine refuses when a message names no product type, brand or line, which is right for
scoring but wrong for a shopper who said "hello" or "something under 1000". When that
happens, a small model call classifies the message and suggests catalogue categories; code
writes the reply and remembers the request so the shopper's next answer completes it.
"""

import re
from typing import Literal

from pydantic import BaseModel, Field, create_model

from .llm import ModelError
from .prompts import DIALOGUE_SYSTEM
from .responder import HINGLISH

Kind = Literal["greeting", "thanks", "help", "shopping", "policy", "off_topic", "unclear"]
MAX_GUESSES = 4


class DialogueAct(BaseModel):
    kind: Kind = "unclear"
    categories: list[str] = Field(default_factory=list, max_length=MAX_GUESSES)


def dialogue_schema(categories: list[str]) -> type[DialogueAct]:
    """Category suggestions can only be real catalogue sub-categories."""
    names = Literal[tuple(categories)]
    return create_model(
        "DialogueAct",
        __base__=DialogueAct,
        categories=(list[names], Field(default_factory=list, max_length=MAX_GUESSES)),
    )


def unanchored_refusal(trace: dict) -> bool:
    """The engine refused only because it could not tell what the shopper wants."""
    reason = trace.get("reason")
    if reason == "interpretation_uncertain":
        return True
    search = trace.get("search") if isinstance(trace.get("search"), dict) else {}
    notes = " ".join(trace.get("normalization_repairs", []))
    unsold = (trace.get("extracted") or {}).get("not_sold_class", "none")
    if reason == "no_matching_product":
        named_unsold = unsold != "none" or "store_does_not_sell_named_class" in notes
        return "unsupported_product_type" in search.get("errors", []) and not named_unsold
    # A model-routed "policy" turn with no policy answer may just be small talk.
    return reason == "policy_gap" and not trace.get("parser_skipped_for_policy")


def hinglish(text: str) -> bool:
    return bool(HINGLISH.search(text))


COPY = {
    "greeting": (
        "Hi! I can find products, compare prices and answer store-policy questions. "
        "What are you looking for?",
        "Namaste! Main products dhoondhne, prices compare karne aur store policy mein madad "
        "kar sakta hoon. Aap kya dhoondh rahe hain?",
    ),
    "thanks": (
        "Happy to help. Anything else you're looking for?",
        "Khushi hui madad karke. Aur kuch chahiye?",
    ),
    "help": (
        "Tell me a product type with anything that matters: budget, colour, size, brand or a "
        "feature. You can also ask about returns, delivery, payments or warranty.",
        "Product type batao aur jo zaroori ho: budget, colour, size, brand ya feature. Returns, "
        "delivery, payment ya warranty ke baare mein bhi pooch sakte hain.",
    ),
    "shopping": (
        "Sure, which kind of product should I look at? I'll keep the rest of your request.",
        "Zaroor, kis type ka product dekhun? Aapki baaki requirement yaad rahegi.",
    ),
    "unclear": (
        "I didn't quite get that. Which product are you looking for, and does budget, colour "
        "or brand matter?",
        "Main theek se samjha nahi. Kaunsa product chahiye, aur budget, colour ya brand "
        "zaroori hai?",
    ),
    "off_topic": (
        "I can only help with Saffron's products and store policies. What would you like to "
        "shop for?",
        "Main sirf Saffron ke products aur store policy mein madad kar sakta hoon. Kya "
        "dhoondhna hai?",
    ),
}
SITUATIONS = {
    "greeting": "Greet the shopper and ask what they are looking for.",
    "thanks": "Acknowledge the thanks and ask if they need anything else.",
    "help": "Explain that they can name a product type with budget, colour, size, brand or a "
    "feature, or ask about returns, delivery, payments or warranty.",
    "shopping": "The shopper wants to shop but did not say which kind of product. Ask which "
    "kind; their other requirements are remembered.",
    "unclear": "The request was not understood. Ask which product they want and whether budget, "
    "colour or brand matters.",
    "off_topic": "Say politely that you can only help with Saffron's products and store "
    "policies, and ask what they would like to shop for.",
}
ACTIONS = {"greeting": "answer", "thanks": "answer", "help": "answer", "off_topic": "refuse"}
REMEMBER = {"shopping", "unclear"}


class Dialogue:
    def __init__(self, model, catalogue):
        self.model = model
        counts: dict[tuple[str, str], int] = {}
        for row in catalogue.rows:
            key = (row["category"], row["sub_category"])
            counts[key] = counts.get(key, 0) + 1
        self.categories = sorted({sub for _, sub in counts})
        # One well-stocked sub-category per department gives varied starting points.
        best: dict[str, tuple[int, str]] = {}
        for (department, sub), n in counts.items():
            best[department] = max(best.get(department, (0, "")), (n, sub))
        self.popular = [sub for _, sub in sorted(best.values(), reverse=True)]
        self.schema = dialogue_schema(self.categories)

    def suggestions(self, guesses: list[str]) -> list[str]:
        """At most two model guesses, then varied popular categories; no repeats."""
        picked = list(dict.fromkeys(guesses))[:2]
        return list(dict.fromkeys(picked + self.popular))[:6]

    def classify(self, message: str, history: list[str]) -> DialogueAct:
        payload = {"shopper_message": message, "recent_messages": history[-3:]}
        try:
            return self.model.structured(DIALOGUE_SYSTEM, payload, self.schema)
        except ModelError:
            return DialogueAct(kind="unclear")

    def respond(
        self, message: str, history: list[str]
    ) -> tuple[dict, str, bool, list[dict]] | None:
        """(result, situation, remember_request, options), or None to keep the refusal."""
        act = self.classify(message, history)
        if act.kind == "policy":
            return None
        kind = act.kind
        text = COPY[kind][1 if hinglish(message) else 0]
        options = []
        if kind in {"greeting", "help", "shopping", "unclear", "off_topic"}:
            chips = self.suggestions(act.categories)
            options = [{"label": c, "message": c.lower(), "product_id": ""} for c in chips]
        result = {
            "action": ACTIONS.get(kind, "clarify"),
            "answer_text": text,
            "cited_product_ids": [],
            "cited_policy_sections": [],
            "stated_prices": [],
            "stated_facts": [],
        }
        return result, SITUATIONS[kind], kind in REMEMBER, options


def price_chips(prices: list[float]) -> list[dict]:
    """Budget suggestions at round amounts that split the actual matches."""
    if len(prices) < 8:
        return []
    ordered = sorted(prices)
    chips = []
    for share in (0.33, 0.66):
        limit = int(-(-ordered[int(len(ordered) * share)] // 100) * 100)
        if limit > ordered[0] and limit not in {c["limit"] for c in chips}:
            chips.append({"limit": limit})
    return [
        {"label": f"Under ₹{c['limit']:,}", "message": f"under {c['limit']}", "product_id": ""}
        for c in chips
    ]


def combine(remembered: str, answer: str) -> str:
    """Read a follow-up answer together with the request that prompted the question."""
    answer = re.sub(r"\s+", " ", answer).strip()
    return f"{remembered.strip()} {answer}"
