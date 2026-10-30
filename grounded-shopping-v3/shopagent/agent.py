"""Transactional, bounded LangGraph shopping agent with explicit completion outcomes."""

import copy
import json
import time
import uuid
from datetime import datetime, timezone
from typing import TypedDict, get_args

from langgraph.graph import END, START, StateGraph

from .catalogue import TOP, Catalogue, quote_present
from .model import ModelError
from .prompts import AGENT, REVIEW, UNDERSTAND
from .schema import Action, Clarify, Decision, Finish, Review, Understanding
from .tools import Session, Tools, empty


class State(TypedDict, total=False):
    question: str
    session: Session
    prior: dict
    tools: Tools
    understanding: Understanding
    rounds: int
    tool_count: int
    reviews: int
    decision: Decision
    terminal: bool
    accepted: bool
    proposal: object
    draft: dict
    answer: dict
    feedback: list
    trace: list
    messages: list


def event(trace, stage, **data):
    trace.append(
        {
            "event_id": uuid.uuid4().hex,
            "utc": datetime.now(timezone.utc).isoformat(),
            "stage": stage,
            **data,
        }
    )
    return trace


class Assistant:
    def __init__(
        self, data_dir, understander, actor, max_rounds=6, max_tools=12, review=True, reviewer=None
    ):
        self.cat = Catalogue(data_dir)
        self.understander, self.actor = understander, actor
        self.reviewer = reviewer or actor
        self.max_rounds, self.max_tools, self.review = max_rounds, max_tools, review
        self.sessions = {}
        g = StateGraph(State)
        for name, fn in [
            ("understand", self.understand),
            ("decide", self.decide),
            ("tools", self.execute),
            ("review", self.check),
            ("finish", self.finish),
        ]:
            g.add_node(name, fn)
        g.add_edge(START, "understand")
        g.add_edge("understand", "decide")
        g.add_edge("decide", "tools")
        g.add_conditional_edges(
            "tools",
            lambda s: (
                "review"
                if s.get("draft") and self.review
                else "finish"
                if s.get("terminal")
                or s["rounds"] >= self.max_rounds
                or s["tool_count"] >= self.max_tools
                else "decide"
            ),
        )
        g.add_conditional_edges(
            "review",
            lambda s: (
                "finish"
                if s.get("terminal") or s["rounds"] >= self.max_rounds or s["reviews"] >= 2
                else "decide"
            ),
        )
        g.add_edge("finish", END)
        self.graph = g.compile()

    def state_context(self, session):
        u = Understanding(english_request="", operation="refine", goals=["context"])
        return Tools(self.cat, session, u, "").context()

    @staticmethod
    def apply_edits(session, u, question):
        policy_only = set(u.task_types) == {"policy"}
        constraints = {} if u.operation == "new" and not policy_only else dict(session.constraints)
        for edit in u.edits:
            if edit.op in {"remove", "replace"}:
                if edit.constraint_id not in constraints:
                    raise ValueError(
                        f"Unknown constraint ID {edit.constraint_id!r}; valid IDs: {list(constraints)}"
                    )
                del constraints[edit.constraint_id]
            if edit.op != "remove":
                if not edit.text.strip():
                    raise ValueError("add/replace requires concrete requirement text")
                if edit.op == "replace":
                    cid = edit.constraint_id
                else:
                    session.constraint_counter += 1
                    cid = f"c{session.constraint_counter}"
                constraints[cid] = {
                    "text": edit.text,
                    "source_quote": edit.source_quote,
                    "field": edit.field,
                    "relation": edit.relation,
                    "value": edit.value,
                    "unit": edit.unit,
                    "goal": edit.goal,
                    "source_quote_verified": quote_present(edit.source_quote, question),
                }
        session.constraints = constraints
        # The proposed full interpretation remains visible to review, but cannot
        # append contradictory requirements into durable state implicitly.
        session.requirements = [c["text"] for c in constraints.values()]
        prior_tasks = session.tasks
        tasks = []
        for i, goal in enumerate(u.goals):
            kinds = u.task_types
            kind = kinds[i] if len(kinds) == len(u.goals) else (kinds[0] if kinds else "browse")
            old = prior_tasks[i] if i < len(prior_tasks) else None
            if u.operation != "new" and old and old.get("kind") == kind:
                tid = old["id"]
            else:
                session.task_counter += 1
                tid = f"t{session.task_counter}"
            tasks.append(
                {
                    "id": tid,
                    "goal_index": i,
                    "description": goal,
                    "kind": kind,
                    "requested_fields": u.tasks[i].requested_fields,
                    "category": u.tasks[i].category,
                }
            )
        session.tasks = tasks
        for constraint in constraints.values():
            if "task_id" not in constraint:
                goal = constraint.get("goal", 0)
                if not 0 <= goal < len(tasks):
                    raise ValueError("Constraint goal must refer to a current task index")
                constraint["task_id"] = tasks[goal]["id"]

    def understand(self, state):
        session, q = state["session"], state["question"]
        payload = {
            "question": q,
            "conversation": state["prior"],
            "catalogue_categories": self.cat.categories,
            "canonical_fields": {
                field: {k: v for k, v in spec.items() if k in {"type", "unit", "meaning"}}
                for fields in [
                    {f: {"type": t} for f, t in TOP.items()},
                    *[
                        self.cat.specs[r["query"]["category"]]
                        for r in state["prior"]["active_results"]
                        if r.get("query") and r["query"]["category"] in self.cat.specs
                    ],
                ]
                for field, spec in fields.items()
            },
        }
        original = copy.deepcopy(session)
        for attempt in range(2):
            u = self.understander.structured(UNDERSTAND, payload, Understanding, "understand")
            proposed = copy.deepcopy(original)
            try:
                self.apply_edits(proposed, u, q)
                session.__dict__.update(proposed.__dict__)
                break
            except ValueError as exc:
                event(state["trace"], "state_edit_error", error=str(exc), proposal=u.model_dump())
                if attempt:
                    raise
                payload["validation_feedback"] = str(exc)
        active_tasks = {t["id"] for t in session.tasks}
        inherited = [
            c["text"] for c in session.constraints.values() if c["task_id"] in active_tasks
        ]
        u.requirements = list(dict.fromkeys(inherited + u.requirements))
        event(
            state["trace"],
            "understand",
            output=u.model_dump(),
            tasks=session.tasks,
            proposed_constraints=session.constraints,
        )
        return {
            "understanding": u,
            "tools": Tools(self.cat, session, u, q),
            "rounds": 0,
            "tool_count": 0,
            "reviews": 0,
            "terminal": False,
            "accepted": False,
            "feedback": [],
            "trace": state["trace"],
        }

    def decide(self, state):
        t, u = state["tools"], state["understanding"]
        payload = {
            "source_question": state["question"],
            "task_contract": t.session.tasks,
            "accepted_constraints": t.session.constraints,
            "english_request": u.english_request,
            "operation": u.operation,
            "goals": u.goals,
            "requirements": u.requirements,
            "task_types": u.task_types,
            "requested_fields": u.requested_fields,
            "conversation": t.context(),
            "catalogue_categories": self.cat.categories,
            "relevant_schemas": {c: self.cat.specs[c] for c in u.categories if c in self.cat.specs},
            "identity_hints": self.cat.discover(state["question"] + " " + u.english_request),
            "feedback": state["feedback"][-3:],
            "rounds_remaining": self.max_rounds - state["rounds"],
        }
        messages = list(state.get("messages", []))
        if not messages:
            messages = [
                {"role": "system", "content": AGENT},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ]
        elif state["feedback"]:
            messages.append(
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "execution_feedback": state["feedback"][-3:],
                            "remaining_rounds": self.max_rounds - state["rounds"],
                            "valid_result_ids": list(t.session.results)[-12:],
                        },
                        ensure_ascii=False,
                    ),
                }
            )
        if hasattr(self.actor, "choose"):
            available = []
            for cls in get_args(Action):
                tool = cls.model_fields["tool"].annotation.__args__[0]
                # Only structural prerequisites gate tools. Initial intent never
                # irreversibly disables a legitimate correction.
                if tool == "compare" and len(t.session.results) < 2:
                    continue
                if tool in {"details", "rank"} and not t.session.results:
                    continue
                if tool == "finish" and not (t.session.results or t.policy_read):
                    continue
                available.append(cls)
            decision, message = self.actor.choose(
                messages,
                available,
                context={
                    "categories": self.cat.categories,
                    "fields": sorted(
                        {f for c in u.categories for f in self.cat.specs.get(c, {})}
                        | {
                            f
                            for o in t.observations
                            if o["tool"] == "schema"
                            for f in o["result"].get("fields", {})
                        }
                    ),
                    "result_ids": list(t.session.results),
                    "policy_sections": list(self.cat.policy) if t.policy_read else [],
                },
            )
            messages.append(message)
        else:
            decision = self.actor.structured(AGENT, payload, Decision, "decide")
        event(state["trace"], "decide", round=state["rounds"] + 1, output=decision.model_dump())
        return {
            "decision": decision,
            "rounds": state["rounds"] + 1,
            "draft": {},
            "proposal": None,
            "messages": messages,
            "trace": state["trace"],
        }

    def execute(self, state):
        tools = state["tools"]
        a = state["decision"].actions[0]
        feedback, messages = list(state["feedback"]), list(state.get("messages", []))
        count = state["tool_count"]

        def tool_message(output):
            if messages and messages[-1].get("tool_calls"):
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": messages[-1]["tool_calls"][0]["id"],
                        "content": json.dumps(output, ensure_ascii=False),
                    }
                )

        proposal = None
        if isinstance(a, (Finish, Clarify)):
            proposal = a
        elif count < self.max_tools:
            count += 1
            observation = tools.execute(a)
            tool_message(observation)
            # Full matched membership is logged locally, not sent repeatedly to models.
            record = tools.session.results.get(observation.get("id"))
            event(
                state["trace"],
                "tool",
                action=a.model_dump(),
                output=observation,
                matched_ids=record["ids"] if record else [],
            )
            if "error" in observation:
                feedback.append(observation["error"])
            elif a.tool in {"search", "details", "rank", "compare"}:
                required = set(state["understanding"].task_types)
                if (
                    "policy" not in required
                    and ("rank" not in required or a.tool == "rank")
                    and ("compare" not in required or a.tool == "compare")
                ):
                    heads = {}
                    for rid in tools.used:
                        record = tools.record(rid)
                        for goal in record.get("goals", [record["goal"]]):
                            heads[goal] = rid
                    proposal = Finish(
                        tool="finish",
                        result_ids=list(dict.fromkeys(heads.values())),
                        covered_goals=list(range(len(state["understanding"].goals))),
                    )
        if proposal:
            try:
                draft = tools.finalize(proposal, pending_review=self.review)
                tools.verify(draft)
                # Close native finish/clarify tool calls before any semantic retry.
                if isinstance(a, (Finish, Clarify)):
                    tool_message({"candidate": draft})
                event(state["trace"], "proposed_finish", action=proposal.model_dump(), draft=draft)
                return {
                    "draft": draft,
                    "proposal": proposal,
                    "terminal": True,
                    "accepted": not self.review,
                    "tool_count": count,
                    "feedback": feedback,
                    "messages": messages,
                    "trace": state["trace"],
                }
            except (ValueError, KeyError, TypeError) as exc:
                if isinstance(a, (Finish, Clarify)):
                    feedback.append(str(exc))
                    tool_message(
                        {
                            "error": str(exc),
                            "valid_result_ids": list(tools.session.results)[-12:],
                            "valid_policy_sections": list(self.cat.policy)
                            if tools.policy_read
                            else [],
                        }
                    )
                    event(state["trace"], "finish_error", error=str(exc))
        return {
            "feedback": feedback,
            "trace": state["trace"],
            "tool_count": count,
            "terminal": False,
            "messages": messages,
        }

    def check(self, state):
        tools, proposal = state["tools"], state["proposal"]
        records = [tools.view(tools.record(rid)) for rid in proposal.result_ids]
        parent_ids = {rid for r in records for rid in r.get("parents", [])}
        policy_sections = getattr(proposal, "policy_sections", [])
        gap = getattr(proposal, "unsupported_policy", False)
        payload = {
            "original_question": state["question"],
            "prior_accepted_state": state["prior"],
            "proposed_task_contract": tools.session.tasks,
            "proposed_constraints": tools.session.constraints,
            "english_request": state["understanding"].english_request,
            "goals": state["understanding"].goals,
            "requirements": state["understanding"].requirements,
            "effective_results": records,
            "parent_results": [tools.view(tools.record(rid)) for rid in parent_ids],
            "selected_policy": {pid: self.cat.policy[pid] for pid in policy_sections},
            "unsupported_policy": gap,
            "complete_policy_if_gap": self.cat.policy_text if gap else "",
            "draft": state["draft"],
            "clarification_reason": getattr(proposal, "question", ""),
        }
        review = self.reviewer.structured(REVIEW, payload, Review, "review")
        expected_ids = {t["id"] for t in tools.session.tasks}
        got_ids = [t.task_id for t in review.tasks]
        issues = list(review.issues)
        if set(got_ids) != expected_ids or len(got_ids) != len(expected_ids):
            issues.append("Review must assess every task ID exactly once")
        issues.extend(b for t in review.tasks for b in t.blockers)
        for t in review.tasks:
            if not t.faithful:
                issues.append(f"Task {t.task_id} has an unfaithful query/evidence")
            valid = {r["id"] for r in records} | {"policy:" + p for p in policy_sections}
            if gap:
                valid.add("policy:gap")
            if any(rid not in valid for rid in t.evidence_ids):
                issues.append(f"Task {t.task_id} cites unselected/unknown evidence")
            if state["draft"]["action"] != "clarify" and not t.evidence_ids:
                issues.append(
                    f"Task {t.task_id} must cite supporting result IDs or policy:section IDs"
                )
        # Availability is a deterministic evidence outcome, not a second model
        # judgement about whether the shopper's wish can be fulfilled.
        action = state["draft"]["action"]
        has_empty = any(r["count"] == 0 for r in records)
        outcome = (
            "clarify"
            if action == "clarify"
            else "answer"
            if action == "answer"
            else "no_match"
            if has_empty
            else "unknown_fact"
        )
        accepted = review.complete and not issues
        output = {
            **review.model_dump(),
            "outcome": outcome if accepted else "revise",
            "complete": accepted,
        }
        event(state["trace"], "review", output=output)
        messages = list(state.get("messages", []))
        if not accepted:
            messages.append(
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "semantic_repair_required": issues
                            or ["Revise the interpretation/evidence"],
                            "instruction": "One repair opportunity. Preserve accepted constraints; correct the named omission.",
                        },
                        ensure_ascii=False,
                    ),
                }
            )
        return {
            "terminal": accepted,
            "accepted": accepted,
            "draft": state["draft"] if accepted else {},
            "reviews": state["reviews"] + 1,
            "feedback": state["feedback"] + ([] if accepted else issues),
            "trace": state["trace"],
            "messages": messages,
        }

    def finish(self, state):
        if state.get("accepted") and state.get("draft"):
            if state["draft"]["action"] != "clarify":
                state["tools"].session.pending = ""
                if isinstance(state.get("proposal"), Finish) and any(
                    state["tools"].record(rid)["kind"] == "compare"
                    for rid in state["proposal"].result_ids
                ):
                    state["tools"].session.compare_ids = []
            return {"answer": state["draft"]}
        event(
            state["trace"],
            "budget_exhausted",
            rounds=state["rounds"],
            tools=state["tool_count"],
            reason="semantic_repair_failed" if state["reviews"] else "decision_budget",
        )
        return {
            "accepted": False,
            "answer": empty(
                "I could not verify that I understood every requirement. Please clarify the product or requirement.",
                "clarify",
            ),
            "trace": state["trace"],
        }

    def respond(self, question, conversation_id="chat"):
        started = time.perf_counter()
        accepted = self.sessions.setdefault(conversation_id, Session())
        working = copy.deepcopy(accepted)
        before = self.state_context(accepted)
        models = list({id(m): m for m in [self.understander, self.actor, self.reviewer]}.values())
        starts = {id(m): len(m.calls) for m in models}
        steps = []
        trace = {}
        committed = False
        try:
            result = self.graph.invoke(
                {
                    "question": question,
                    "session": working,
                    "prior": copy.deepcopy(before),
                    "trace": steps,
                },
                config={"recursion_limit": 40},
            )
            out = result["answer"]
            result["tools"].verify(out)
            committed = bool(result.get("accepted"))
            if committed:
                working.history = (working.history + [question])[-3:]
                self.sessions[conversation_id] = working
            trace = {
                "understanding": result["understanding"].model_dump(),
                "rounds": result["rounds"],
                "tool_count": result["tool_count"],
                "reviews": result["reviews"],
                "feedback": result["feedback"],
            }
        except (ModelError, ValueError, KeyError, TypeError) as exc:
            out = empty(
                "I could not reliably complete this request. Please clarify the product or requirement.",
                "clarify",
            )
            trace = {"error": f"{type(exc).__name__}: {exc}"}
            event(steps, "handled_error", error=trace["error"])
        calls = [c for m in models for c in m.calls[starts[id(m)] :]]
        out.update(
            latency_ms=round((time.perf_counter() - started) * 1000, 3),
            tokens_in=sum(c.get("tokens_in", 0) for c in calls),
            tokens_out=sum(c.get("tokens_out", 0) for c in calls),
        )
        event(steps, "state_commit" if committed else "state_rollback")
        trace.update(
            question=question,
            state_before=before,
            proposed_state=self.state_context(working),
            state_after=self.state_context(self.sessions[conversation_id]),
            state_committed=committed,
            steps=steps,
            calls=calls,
        )
        return out, trace
