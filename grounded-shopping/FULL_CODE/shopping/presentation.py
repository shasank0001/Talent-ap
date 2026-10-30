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
from .guide import (
    SearchState,
    ShoppingGuide,
    alternatives_situation,
    plain_alternatives,
    plain_reply,
    situation,
)
from .normalization import VARIANT_FIELDS
from .responder import HINGLISH, ReplyFacts, Responder, natural_or_template
from .schema import Adjustment, Constraint, Conversation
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
        self.guide = ShoppingGuide(assistant.catalogue) if dialogue else None
        self.searches: dict[str, SearchState] = {}

    def reset(self, conversation_id: str) -> None:
        with self.lock:
            self.assistant.conversations.pop(conversation_id, None)
            self.recent.pop(conversation_id, None)
            self.awaiting.pop(conversation_id, None)
            self.searches.pop(conversation_id, None)

    def _touch(self, conversation_id: str) -> None:
        self.recent[conversation_id] = None
        self.recent.move_to_end(conversation_id)
        while len(self.recent) > MAX_CONVERSATIONS:
            old, _ = self.recent.popitem(last=False)
            self.assistant.conversations.pop(old, None)
            self.awaiting.pop(old, None)
            self.searches.pop(old, None)

    def reply(
        self,
        conversation_id: str,
        message: str,
        natural: bool = True,
        selected_id: str | None = None,
        adjust: Adjustment | None = None,
    ) -> dict:
        with self.lock:
            self._touch(conversation_id)
            remembered = self.awaiting.pop(conversation_id, None)
            exact = selected_id or adjust
            effective = combine(remembered, message) if remembered and not exact else message
            result, trace = self.assistant.respond(effective, conversation_id, selected_id, adjust)
            if effective != message:
                trace["combined_with_previous_request"] = effective
            options = self.follow_up(conversation_id, effective, result, trace)
            options = options or self.guide_turn(conversation_id, message, result, trace, adjust)
            rows = [self.assistant.catalogue.by_id[p] for p in result["cited_product_ids"]]
            sections = {
                s: self.assistant.policy_sections[s] for s in result["cited_policy_sections"]
            }
            text, source, note = (
                trace.get("guide_fallback") or result["answer_text"],
                "template",
                "",
            )
            reply_ms, tokens = 0.0, (0, 0)
            if natural and self.responder and result["answer_text"]:
                started, before = time.perf_counter(), len(self.assistant.model.calls)
                history = self.assistant.conversations[conversation_id].history[:-1]
                facts = self.facts(message, result, trace, rows, sections, history)
                fallback = trace.get("guide_fallback") or result["answer_text"]
                text, source, note = natural_or_template(self.responder, facts, fallback)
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

    def search_state(self, conversation_id: str, plan) -> SearchState:
        key = f"{plan.sub_category}|{plan.brand}|{plan.product_line}"
        state = self.searches.get(conversation_id)
        if state is None or state.key != key or plan.operation == "new_search":
            state = self.searches[conversation_id] = SearchState(key=key)
        return state

    def guide_turn(self, conversation_id, message, result, trace, adjust) -> list[dict]:
        """Shop-assistant layer: narrow broad results with one question, recommend with
        reasons, and offer the closest alternatives when nothing matches (result in place)."""
        plan = self.assistant.conversations[conversation_id].plan
        if not self.guide or plan is None or plan.route == "policy":
            return []
        reason = trace.get("reason")
        if reason == "no_matching_product" and plan.constraints and not plan.unsupported_product:
            options = self.guide.alternatives(plan)
            if options:
                trace["guide_situation"] = alternatives_situation(options)
                trace["guide_fallback"] = plain_alternatives(
                    self.hinglish(conversation_id, message)
                )
            return [
                {k: o[k] for k in ("label", "message", "product_id", "adjust")} for o in options
            ]
        if reason != "matching_options":
            return []
        state = self.search_state(conversation_id, plan)
        if adjust:
            state.asked.add(adjust.field)
        state.quiet = state.quiet or self.guide.wants_everything(message)
        note = self.apply_recipient(plan, message, trace, state)
        by_id = self.assistant.catalogue.by_id
        rows = [by_id[p] for p in trace.get("candidate_ids", []) if p in by_id]
        if not rows:
            return []
        question = self.guide.question(rows, plan, state)
        if question:
            state.questions += 1
            state.asked.add(question.field)
        curated, reasons = self.guide.curate(rows)
        fields = list(dict.fromkeys(plan.requested_fields or ["price_inr"]))
        if "best rated" in reasons.values():
            fields.append("rating")
        rendered = self.assistant.render(curated, fields, "answer", "Matching options:")
        self.assistant.verify(rendered)
        for key in ("action", "answer_text", "cited_product_ids", "stated_prices", "stated_facts"):
            result[key] = rendered[key]
        trace["guide_situation"] = situation(question, reasons, note)
        hinglish = self.hinglish(conversation_id, message)
        trace["guide_fallback"] = plain_reply(len(rows), question, hinglish)
        return question.options if question else []

    def hinglish(self, conversation_id: str, message: str) -> bool:
        history = self.assistant.conversations[conversation_id].history[-3:]
        return bool(HINGLISH.search(" ".join([*history, message])))

    def apply_recipient(self, plan, message: str, trace: dict, state: SearchState) -> str:
        """'for my father' selects men's products when the category records gender."""
        gender = self.guide.recipient(message)
        if not gender or any(c.field == "gender" for c in plan.constraints):
            return ""
        by_id = self.assistant.catalogue.by_id
        values = {by_id[p]["attributes"].get("gender") for p in trace.get("candidate_ids", [])}
        if gender not in values:
            return ""
        plan.constraints.append(Constraint(field="gender", value=gender, evidence="who it is for"))
        rerun: dict = {}
        self.assistant.answer_products(plan, rerun)
        trace.update(
            search=rerun["search"],
            candidate_ids=rerun["candidate_ids"],
            effective_plan=plan.model_dump(),
        )
        state.asked.add("gender")
        return f"Showing {gender}'s options because the shopper said who it is for."

    @staticmethod
    def facts(message, result, trace, rows, sections, history=None) -> ReplyFacts:
        plan = trace.get("effective_plan") or {}
        asked = [f for f in plan.get("requested_fields", []) if ":" not in f]
        stated = [f["field"] for f in result["stated_facts"]]
        fields = [
            f for f in dict.fromkeys(asked + stated) if f not in {"price_inr", "stock_status"}
        ]
        search = trace.get("search") if isinstance(trace.get("search"), dict) else {}
        count = search.get("match_count", len(rows)) if rows else 0
        wanted = (
            trace.get("guide_situation")
            or trace.get("dialogue_situation")
            or describe(result, trace, rows, differing_fields(rows))
        )
        earlier = " ".join(history[-3:]) if history else ""
        return ReplyFacts(message, result["action"], rows, sections, count, fields, wanted, earlier)

    def options(self, result: dict, trace: dict, rows: list[dict], extra: list) -> list[dict]:
        if extra or trace.get("guide_situation"):
            return extra  # The guide decided this turn's suggestions, including none.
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
