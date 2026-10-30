"""Deterministic decisions and rendering from catalogue/policy evidence."""

import json
import re
import time
from typing import Literal

from pydantic import Field, create_model

from .catalogue import Catalogue, field_value
from .config import Settings
from .interpretation import InterpretationError, Interpreter
from .llm import LocalModel, ModelError
from .prompts import POLICY_SYSTEM
from .schema import Adjustment, Constraint, Conversation, PolicySelection, QueryPlan


def empty_answer(text: str) -> dict:
    return {
        "action": "refuse",
        "answer_text": text,
        "cited_product_ids": [],
        "cited_policy_sections": [],
        "stated_prices": [],
        "stated_facts": [],
    }


def display(value) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(map(str, value))
    return str(value).replace("_", " ")


class ShoppingAssistant:
    def __init__(self, settings: Settings, model: LocalModel):
        self.settings = settings
        self.catalogue = Catalogue(settings.data_dir)
        self.model = model
        self.interpreter = Interpreter(
            self.catalogue, model, settings.normalization_mode, settings.conflict_fallback
        )
        self.conversations: dict[str, Conversation] = {}
        self.policy_text = (settings.data_dir / "policy.md").read_text()
        self.policy_sections = self._policy_sections(self.policy_text)
        # Constrained decoding may only emit real subsection IDs.
        self.policy_schema = create_model(
            "PolicySelection",
            __base__=PolicySelection,
            sections=(list[Literal[tuple(self.policy_sections)]], Field(default_factory=list)),
        )

    @staticmethod
    def _policy_sections(text: str) -> dict[str, str]:
        sections = {}
        for match in re.finditer(
            r"^### (\d+\.\d+) ([^\n]+)\n(.*?)(?=^## |^### |\Z)", text, re.M | re.S
        ):
            sections[match[1]] = match[3].strip()
        return sections

    def respond(
        self,
        text: str,
        conversation_id: str = "interactive",
        selected_id: str | None = None,
        adjust: Adjustment | None = None,
    ) -> tuple[dict, dict]:
        """Answer one turn. `selected_id` (a picked variant) and `adjust` (a tapped refinement)
        are applied exactly to the conversation instead of being re-parsed from text."""
        started = time.perf_counter()
        call_start = len(self.model.calls)
        conversation = self.conversations.setdefault(conversation_id, Conversation())
        trace = {"question": text, "state_before": conversation.model_dump()}
        try:
            if not text.strip():
                result = empty_answer("Please enter a shopping or store-policy question.")
                trace["reason"] = "empty_question"
            else:
                previous_pending = list(conversation.pending_ids)
                delta = (
                    self.selection(conversation, selected_id, trace)
                    or self.adjustment(conversation, adjust, trace)
                    or self.interpreter.extract(text, conversation, trace)
                )
                comparison = self.resolve_comparison_target(conversation, delta)
                if comparison is not None:
                    plan = comparison
                else:
                    plan = delta if delta.route == "policy" else conversation.update(delta)
                trace["effective_plan"] = plan.model_dump()
                if plan.route == "policy":
                    result = self.answer_policy(text, conversation, trace)
                else:
                    resolving = delta.operation == "resolve_variant" and comparison is None
                    within_ids = previous_pending if resolving else None
                    result = self.answer_products(plan, trace, within_ids)
                    if plan.route == "both":
                        policy = self.answer_policy(text, conversation, trace)
                        result = self.combine(result, policy)
                clarifying = result["action"] == "clarify"
                conversation.pending_ids = trace.get("candidate_ids", []) if clarifying else []
                conversation.pending_target = trace.get("pending_target") if clarifying else None
            self.verify(result)
        except InterpretationError as exc:
            trace.update(reason="interpretation_uncertain", error=str(exc))
            if len(conversation.pending_ids) >= 2:
                matches = [
                    self.catalogue.by_id[pid]
                    for pid in conversation.pending_ids
                    if pid in self.catalogue.by_id
                ]
                result = self.render(
                    matches,
                    conversation.plan.requested_fields if conversation.plan else ["price_inr"],
                    "clarify",
                    "I couldn't reliably interpret that reply. "
                    "Which of these variants do you mean?",
                )
            else:
                result = empty_answer(
                    "I couldn't reliably interpret those requirements. Could you rephrase the "
                    "product, feature or constraint? I haven't established that the catalogue "
                    "has no match."
                )
                result["action"] = "clarify"
        except ModelError as exc:
            result = empty_answer(
                "I couldn't reliably interpret that question. Please rephrase it; "
                "I won't guess a product or policy."
            )
            trace.update(reason="model_error", error=str(exc))
        conversation.history = ([*conversation.history, text])[-3:]
        calls = self.model.calls[call_start:]
        result.update(
            latency_ms=round((time.perf_counter() - started) * 1000, 3),
            tokens_in=sum(c.get("tokens_in", 0) for c in calls),
            tokens_out=sum(c.get("tokens_out", 0) for c in calls),
        )
        trace["calls"] = calls
        trace["state_after"] = conversation.model_dump()
        return result, trace

    @staticmethod
    def selection(conversation: Conversation, selected_id: str | None, trace: dict):
        if not selected_id or selected_id not in conversation.pending_ids:
            return None
        trace["selected_product"] = selected_id
        picked = Constraint(field="product_id", value=selected_id, evidence="picked option")
        return QueryPlan(operation="resolve_variant", follow_up=True, constraints=[picked])

    def adjustment(
        self, conversation: Conversation, adjust: Adjustment | None, trace: dict
    ) -> QueryPlan | None:
        plan = conversation.plan
        if adjust is None or plan is None or adjust.field not in self.catalogue.filterable:
            return None
        trace["adjustment"] = adjust.model_dump()
        keep = {
            "operation": "refine_search",
            "follow_up": True,
            "route": "product",
            "intent": plan.intent,
            "requested_fields": list(plan.requested_fields),
        }
        if adjust.kind == "relax":
            return QueryPlan(**keep, remove_constraints=[adjust.field])
        picked = Constraint(
            field=adjust.field, op=adjust.op, value=adjust.value, evidence="picked option"
        )
        return QueryPlan(**keep, constraints=[picked])

    @staticmethod
    def resolve_comparison_target(conversation: Conversation, delta: QueryPlan) -> QueryPlan | None:
        """Apply a variant reply to the comparison target that asked for it; keep the others."""
        index = conversation.pending_target
        plan = conversation.plan
        if index is None or plan is None or delta.route == "policy" or not delta.constraints:
            return None
        if delta.operation != "resolve_variant" or index >= len(plan.targets):
            return None
        plan = plan.model_copy(deep=True)
        target = plan.targets[index]
        changed = {c.field for c in delta.constraints}
        target.constraints = [c for c in target.constraints if c.field not in changed]
        target.constraints.extend(delta.constraints)
        conversation.plan = plan
        conversation.pending_target = None
        return plan

    def answer_policy(self, text: str, conversation: Conversation, trace: dict) -> dict:
        selection = self.model.structured(
            POLICY_SYSTEM,
            {
                "question": text,
                "history": conversation.history,
                "complete_policy": self.policy_text,
            },
            self.policy_schema,
        )
        trace["policy_selection"] = selection.model_dump()
        ids = list(dict.fromkeys(selection.sections))
        if selection.unsupported or not ids:
            trace["reason"] = "policy_gap"
            return empty_answer(
                "The supplied store policy does not specify that, so I can't confirm it."
            )
        if any(s not in self.policy_sections for s in ids):
            raise ModelError("Model selected a policy section that does not exist")
        result = empty_answer("")
        result.update(
            action="answer",
            cited_policy_sections=ids,
            answer_text="\n\n".join(f"{self.policy_sections[s]} [Policy {s}]" for s in ids),
        )
        trace["reason"] = "policy_quoted_verbatim"
        return result

    def answer_products(
        self, plan: QueryPlan, trace: dict, within_ids: list[str] | None = None
    ) -> dict:
        if plan.intent == "compare" and plan.targets:
            return self.answer_comparison(plan, trace)
        matches, search_trace = self.catalogue.search(plan, within_ids=within_ids)
        trace.update(search=search_trace, candidate_ids=[r["product_id"] for r in matches])
        if within_ids is not None:
            trace["pending_candidate_scope"] = within_ids
        if not matches:
            return self.answer_no_match(plan, trace, within_ids)
        fields = list(dict.fromkeys(plan.requested_fields or ["price_inr"]))
        if plan.intent in {"cheapest", "most_expensive", "highest_rated"}:
            return self.answer_ranking(plan.intent, matches, fields, trace)
        if plan.intent == "browse":
            trace["reason"] = "matching_options"
            # Stable price ordering selects display examples, never establishes uniqueness.
            ordered = sorted(matches, key=lambda r: (r["price_inr"], r["product_id"]))
            return self.render(ordered, fields, "answer", "Matching options:")
        return self.answer_single(matches, fields, trace)

    def answer_comparison(self, plan: QueryPlan, trace: dict) -> dict:
        resolved, traces = [], []
        for index, target in enumerate(plan.targets):
            matches, detail = self.catalogue.search(plan, target)
            traces.append(detail)
            if not matches:
                trace.update(search=traces, reason="comparison_target_missing")
                return empty_answer(
                    "I couldn't find every requested product in the catalogue, "
                    "so I can't make that comparison."
                )
            if len(matches) > 1 and len({r["price_inr"] for r in matches}) > 1:
                trace.update(
                    search=traces,
                    reason="comparison_target_ambiguous",
                    candidate_ids=[r["product_id"] for r in matches],
                    pending_target=index,
                )
                prompt = "Which variant do you mean for the comparison?"
                return self.render(matches, ["price_inr"], "clarify", prompt)
            resolved.extend(matches)
        matches = list({r["product_id"]: r for r in resolved}.values())
        trace.update(
            search=traces, candidate_ids=[r["product_id"] for r in matches], reason="comparison"
        )
        fields = list(dict.fromkeys(["price_inr", *plan.requested_fields]))
        result = self.render(matches, fields, "answer")
        best = min(matches, key=lambda r: r["price_inr"])
        result["answer_text"] += (
            f"\nLowest price among these: {best['title']} [{best['product_id']}]."
        )
        return result

    def answer_no_match(self, plan: QueryPlan, trace: dict, within_ids: list[str] | None) -> dict:
        if within_ids:
            trace.update(reason="pending_variant_not_resolved", candidate_ids=within_ids)
            return self.render(
                [self.catalogue.by_id[p] for p in within_ids],
                plan.requested_fields or ["price_inr"],
                "clarify",
                "That reply doesn't identify a matching previous variant. "
                "Which of these did you mean?",
            )
        trace["reason"] = "no_matching_product"
        return empty_answer(
            "I couldn't find a product matching those requirements in our catalogue."
        )

    def answer_ranking(self, intent: str, matches: list[dict], fields: list[str], trace) -> dict:
        field = "rating" if intent == "highest_rated" else "price_inr"
        eligible = [r for r in matches if field_value(r, field) is not None]
        if not eligible:
            trace["reason"] = "ranking_field_unknown"
            return self.unknown(matches, [field])
        best = (min if intent == "cheapest" else max)(field_value(r, field) for r in eligible)
        winners = [r for r in eligible if field_value(r, field) == best]
        trace["reason"] = "exhaustive_numeric_ranking"
        label = f"Matching {intent.replace('_', ' ')} option(s):"
        return self.render(winners, list(dict.fromkeys([field, *fields])), "answer", label)

    def answer_single(self, matches: list[dict], fields: list[str], trace: dict) -> dict:
        signatures = {
            json.dumps([field_value(r, f) for f in fields], sort_keys=True) for r in matches
        }
        if len(matches) > 1 and len(signatures) > 1:
            trace["reason"] = "requested_values_differ"
            prompt = "Several variants match. Which one do you mean?"
            return self.render(matches, fields, "clarify", prompt)
        missing = [f for f in fields if any(field_value(r, f) is None for r in matches)]
        # The only default for a missing product field is explicitly documented in policy.
        unsupported = [f for f in missing if f != "warranty_months"]
        if unsupported:
            trace["reason"] = "requested_field_unknown"
            return self.unknown(matches, unsupported)
        trace["reason"] = "unique_or_shared_answer"
        result = self.render(matches, fields, "answer")
        if "warranty_months" in missing:
            result["cited_policy_sections"].append("3.1")
            result["answer_text"] += (
                "\nNo brand warranty is listed; the policy says this means no brand warranty. "
                "[Policy 3.1]"
            )
        return result

    def unknown(self, matches: list[dict], fields: list[str]) -> dict:
        shown = matches[: self.settings.max_shown]
        result = empty_answer(
            "The catalogue does not specify "
            + ", ".join(f.replace("_", " ") for f in fields)
            + " for "
            + "; ".join(f"{r['title']} [{r['product_id']}]" for r in shown)
            + ", so I can't confirm it."
        )
        result["cited_product_ids"] = [r["product_id"] for r in shown]
        return result

    def render(self, matches: list[dict], fields: list[str], action: str, prefix: str = "") -> dict:
        result = empty_answer("")
        result["action"] = action
        fields = list(dict.fromkeys(fields + (["stock_status"] if "price_inr" in fields else [])))
        lines = [prefix] if prefix else []
        shown = matches[: self.settings.max_shown]
        for row in shown:
            pid = row["product_id"]
            result["cited_product_ids"].append(pid)
            values = []
            for field in fields:
                value = field_value(row, field)
                if value is None:
                    values.append(f"{field.replace('_', ' ')}: not listed")
                elif field == "price_inr":
                    values.append(f"₹{value:,}")
                    result["stated_prices"].append({"product_id": pid, "price_inr": value})
                else:
                    values.append(f"{field.replace('_', ' ')}: {display(value)}")
                    result["stated_facts"].append(
                        {"product_id": pid, "field": field, "value": value}
                    )
            # Duplicate titles require attributes in clarification labels.
            if action == "clarify":
                variant = ", ".join(
                    f"{k}: {display(v)}"
                    for k, v in row["attributes"].items()
                    if k
                    in {
                        "colour",
                        "pack_of",
                        "pieces",
                        "containers",
                        "capacity_l",
                        "volume_ml",
                        "material",
                        "gender",
                        "sizes",
                    }
                )
                if variant:
                    values.append(variant)
            lines.append(f"{row['title']} [{pid}] — " + "; ".join(values) + ".")
        if len(matches) > len(shown):
            # This is a computed result count; citations remain limited to displayed products.
            lines.append(f"Showing {len(shown)} of {len(matches)} matching products.")
        result["answer_text"] = "\n".join(lines)
        return result

    @staticmethod
    def combine(product: dict, policy: dict) -> dict:
        result = dict(product)
        result["answer_text"] += "\n\n" + policy["answer_text"]
        for key in ("cited_product_ids", "cited_policy_sections", "stated_prices", "stated_facts"):
            result[key] = product[key] + policy[key]
        if product["action"] == "answer" and policy["action"] == "refuse":
            result["action"] = "refuse"
        return result

    def verify(self, result: dict) -> None:
        """Check canonical facts before sending text generated only from those facts."""
        cited = set(result["cited_product_ids"])
        for pid in cited:
            if pid not in self.catalogue.by_id:
                raise ValueError(f"Unknown citation {pid}")
        for fact in result["stated_prices"]:
            if (
                fact["product_id"] not in cited
                or fact["price_inr"] != self.catalogue.by_id[fact["product_id"]]["price_inr"]
            ):
                raise ValueError("Price verification failed")
        for fact in result["stated_facts"]:
            row = self.catalogue.by_id.get(fact["product_id"])
            if (
                row is None
                or fact["product_id"] not in cited
                or field_value(row, fact["field"]) != fact["value"]
            ):
                raise ValueError("Fact verification failed")
        for section in result["cited_policy_sections"]:
            if section not in self.policy_sections:
                raise ValueError("Policy citation verification failed")
