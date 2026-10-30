"""Turn a verified engine result into what a shopper sees: reply, product cards, citations.

Cards and citations are copied from catalogue/policy records by code; only the reply wording
may come from the model, and only after `responder` verifies it.
"""

import re
import threading
import time
from collections import OrderedDict

from .dialogue import Dialogue, combine, price_chips, unanchored_refusal
from .engine import ShoppingAssistant
from .normalization import VARIANT_FIELDS
from .responder import ReplyFacts, Responder, natural_or_template
from .schema import Conversation
from .situations import describe

MAX_CONVERSATIONS = 200
HIDDEN_ATTRIBUTES = {"colour"}


def product_card(row: dict) -> dict:
    discount = row["mrp_inr"] - row["price_inr"]
    return {
        "id": row["product_id"],
        "title": row["title"],
        "brand": row["brand"],
        "category": row["sub_category"],
        "price": row["price_inr"],
        "mrp": row["mrp_inr"],
        "discount": discount,
        "discount_pct": round(100 * discount / row["mrp_inr"]) if row["mrp_inr"] else 0,
        "stock": row["stock_status"],
        "rating": row.get("rating"),
        "reviews": row.get("review_count", 0),
        "colour": row["attributes"].get("colour"),
        "attributes": {k: v for k, v in row["attributes"].items() if k not in HIDDEN_ATTRIBUTES},
    }


def browse_catalogue(
    rows: list[dict], query: str = "", category: str = "", offset: int = 0, limit: int = 40
) -> dict:
    """Page through the catalogue exactly as stored: substring search, optional category."""
    words = query.lower().split()
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["sub_category"]] = counts.get(row["sub_category"], 0) + 1
    matches = [
        row
        for row in rows
        if (not category or row["sub_category"] == category)
        and all(
            w in f"{row['title']} {row['brand']} {row['sub_category']} {row['product_id']}".lower()
            for w in words
        )
    ]
    matches.sort(key=lambda r: (r["sub_category"], r["title"], r["product_id"]))
    return {
        "total": len(matches),
        "offset": offset,
        "items": [product_card(row) for row in matches[offset : offset + limit]],
        "categories": [{"name": c, "count": n} for c, n in sorted(counts.items())],
    }


def differing_fields(rows: list[dict]) -> list[str]:
    """Variant fields whose values differ across the candidates (lists are too noisy)."""
    return [
        key
        for key in sorted(VARIANT_FIELDS)
        if len({str(r["attributes"].get(key)) for r in rows}) > 1
        and not any(isinstance(r["attributes"].get(key), list) for r in rows)
    ]


def short_title(row: dict) -> str:
    return row["title"].split(" - ")[0]


def clarify_options(rows: list[dict]) -> list[dict]:
    """Quick replies that name the product, or what differs between its variants."""
    differing = differing_fields(rows)
    same_product = len({short_title(r) for r in rows}) == 1
    options, seen = [], set()
    for row in rows:
        parts = [
            f"{k.replace('_', ' ')} {row['attributes'][k]}"
            if k not in {"colour", "material"}
            else str(row["attributes"][k])
            for k in differing
            if k in row["attributes"]
        ]
        label = " · ".join(parts) if same_product and parts else short_title(row)
        if label in seen:
            continue
        seen.add(label)
        if row["stock_status"] == "out_of_stock":
            label += " · out of stock"
        message = label.replace(" · ", " ") + (" wala" if same_product and parts else "")
        options.append({"label": label, "message": message, "product_id": row["product_id"]})
    return options


def policy_titles(text: str) -> dict[str, str]:
    return dict(re.findall(r"^### (\d+\.\d+) ([^\n]+)$", text, re.M))


class ChatService:
    """Thread-safe conversations for the web API; one model request at a time."""

    def __init__(
        self,
        assistant: ShoppingAssistant,
        responder: Responder | None,
        dialogue: Dialogue | None = None,
    ):
        self.assistant = assistant
        self.responder = responder
        self.dialogue = dialogue
        self.titles = policy_titles(assistant.policy_text)
        self.lock = threading.Lock()
        self.recent: OrderedDict[str, None] = OrderedDict()
        # The request a follow-up question was about, completed by the shopper's next answer.
        self.awaiting: dict[str, str] = {}

    def reset(self, conversation_id: str) -> None:
        with self.lock:
            self.assistant.conversations.pop(conversation_id, None)
            self.recent.pop(conversation_id, None)
            self.awaiting.pop(conversation_id, None)

    def _touch(self, conversation_id: str) -> None:
        self.recent[conversation_id] = None
        self.recent.move_to_end(conversation_id)
        while len(self.recent) > MAX_CONVERSATIONS:
            old, _ = self.recent.popitem(last=False)
            self.assistant.conversations.pop(old, None)
            self.awaiting.pop(old, None)

    def reply(
        self,
        conversation_id: str,
        message: str,
        natural: bool = True,
        selected_id: str | None = None,
    ) -> dict:
        with self.lock:
            self._touch(conversation_id)
            remembered = self.awaiting.pop(conversation_id, None)
            effective = combine(remembered, message) if remembered and not selected_id else message
            result, trace = self.assistant.respond(effective, conversation_id, selected_id)
            if effective != message:
                trace["combined_with_previous_request"] = effective
            options = self.follow_up(conversation_id, effective, result, trace)
            rows = [self.assistant.catalogue.by_id[p] for p in result["cited_product_ids"]]
            sections = {
                s: self.assistant.policy_sections[s] for s in result["cited_policy_sections"]
            }
            text, source, note = result["answer_text"], "template", ""
            reply_ms, tokens = 0.0, (0, 0)
            if natural and self.responder and result["answer_text"]:
                started, before = time.perf_counter(), len(self.assistant.model.calls)
                facts = self.facts(message, result, trace, rows, sections)
                text, source, note = natural_or_template(
                    self.responder, facts, result["answer_text"]
                )
                calls = self.assistant.model.calls[before:]
                tokens = (
                    sum(c.get("tokens_in", 0) for c in calls),
                    sum(c.get("tokens_out", 0) for c in calls),
                )
                reply_ms = (time.perf_counter() - started) * 1000
            wording = {
                "text": text,
                "source": source,
                "note": note,
                "ms": reply_ms,
                "tokens": tokens,
            }
            return self.payload(conversation_id, result, trace, rows, sections, wording, options)

    def follow_up(self, conversation_id: str, message: str, result: dict, trace: dict) -> list:
        """Replace an "I don't know what you want" refusal with a question back (in place)."""
        if not self.dialogue or not unanchored_refusal(trace):
            return []
        started, before = time.perf_counter(), len(self.assistant.model.calls)
        history = self.assistant.conversations[conversation_id].history[:-1]
        outcome = self.dialogue.respond(message, history)
        if outcome is None:
            return []
        replacement, situation, remember, options = outcome
        calls = self.assistant.model.calls[before:]
        replacement.update(
            latency_ms=round(result["latency_ms"] + (time.perf_counter() - started) * 1000, 3),
            tokens_in=result["tokens_in"] + sum(c.get("tokens_in", 0) for c in calls),
            tokens_out=result["tokens_out"] + sum(c.get("tokens_out", 0) for c in calls),
        )
        result.clear()
        result.update(replacement)
        trace.update(reason="follow_up_question", dialogue_situation=situation)
        if remember:
            self.awaiting[conversation_id] = message
        return options

    @staticmethod
    def facts(message, result, trace, rows, sections) -> ReplyFacts:
        plan = trace.get("effective_plan") or {}
        asked = [f for f in plan.get("requested_fields", []) if ":" not in f]
        stated = [f["field"] for f in result["stated_facts"]]
        fields = [
            f for f in dict.fromkeys(asked + stated) if f not in {"price_inr", "stock_status"}
        ]
        search = trace.get("search") if isinstance(trace.get("search"), dict) else {}
        count = search.get("match_count", len(rows)) if rows else 0
        situation = trace.get("dialogue_situation") or describe(
            result, trace, rows, differing_fields(rows)
        )
        return ReplyFacts(message, result["action"], rows, sections, count, fields, situation)

    def options(self, result: dict, trace: dict, rows: list[dict], extra: list) -> list[dict]:
        if extra:
            return extra
        if result["action"] == "clarify" and rows:
            return clarify_options(rows)
        if trace.get("reason") == "matching_options":
            by_id = self.assistant.catalogue.by_id
            prices = [by_id[p]["price_inr"] for p in trace.get("candidate_ids", []) if p in by_id]
            return price_chips(prices)
        return []

    def payload(self, conversation_id, result, trace, rows, sections, wording, extra) -> dict:
        search = trace.get("search") if isinstance(trace.get("search"), dict) else {}
        plan = trace.get("effective_plan") or {}
        conversation: Conversation = self.assistant.conversations[conversation_id]
        return {
            "conversation_id": conversation_id,
            "action": result["action"],
            "text": wording["text"],
            "text_source": wording["source"],
            "text_check": wording["note"],
            "template_text": result["answer_text"],
            "products": [product_card(row) for row in rows],
            "total_matches": search.get("match_count", len(rows)),
            "policy": [
                {"section": s, "title": self.titles.get(s, ""), "text": body}
                for s, body in sections.items()
            ],
            "options": self.options(result, trace, rows, extra),
            "reason": trace.get("reason", ""),
            "understood": {
                "intent": plan.get("intent"),
                "category": plan.get("sub_category"),
                "brand": plan.get("brand"),
                "product_line": plan.get("product_line"),
                "constraints": [
                    f"{c['field']} {c['op']} {c['value']}" for c in plan.get("constraints", [])
                ],
                "asked": plan.get("requested_fields", []),
            },
            "context_turns": len(conversation.history),
            "carried_request": trace.get("combined_with_previous_request", ""),
            "metrics": {
                "engine_ms": result["latency_ms"],
                "reply_ms": round(wording["ms"], 1),
                "total_ms": round(result["latency_ms"] + wording["ms"], 1),
                "tokens_in": result["tokens_in"] + wording["tokens"][0],
                "tokens_out": result["tokens_out"] + wording["tokens"][1],
            },
        }
