"""Bounded LangGraph: understand -> decide <-> tools -> review -> verified finish."""

import json
import time
from typing import TypedDict, get_args

from langgraph.graph import END, START, StateGraph

from .catalogue import Catalogue
from .model import ModelError
from .prompts import AGENT, REVIEW, UNDERSTAND
from .schema import Action, Clarify, Decision, Finish, Review, Understanding
from .tools import Session, Tools, empty


class State(TypedDict, total=False):
    question: str
    session: Session
    tools: Tools
    understanding: Understanding
    rounds: int
    tool_count: int
    reviews: int
    decision: Decision
    terminal: bool
    proposal: object
    draft: dict
    answer: dict
    feedback: list
    trace: list
    messages: list


class Assistant:
    def __init__(self, data_dir, understander, actor, max_rounds=6, max_tools=12, review=True):
        self.cat = Catalogue(data_dir)
        self.understander = understander
        self.actor = actor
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
                if s.get("draft") and self.review and not isinstance(s.get("proposal"), Clarify)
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

    def state_context(self, s):
        # No fabricated understanding is needed to expose existing memory.
        u = Understanding(english_request="", operation="refine", goals=["context"])
        return Tools(self.cat, s, u, "").context()

    def understand(self, state):
        q = state["question"]
        session = state["session"]
        u = self.understander.structured(
            UNDERSTAND,
            {
                "question": q,
                "conversation": self.state_context(session),
                "catalogue_categories": self.cat.categories,
            },
            Understanding,
            "understand",
        )
        if u.operation == "new":
            session.requirements = list(u.requirements)
            # Do not erase an active search for an unrelated policy turn; new searches
            # replace it when the model actually calls a product tool.
        else:
            session.requirements = list(dict.fromkeys(session.requirements + u.requirements))[-20:]
        return {
            "understanding": u,
            "tools": Tools(self.cat, session, u, q),
            "rounds": 0,
            "tool_count": 0,
            "reviews": 0,
            "terminal": False,
            "feedback": [],
            "trace": [{"stage": "understand", "output": u.model_dump()}],
        }

    def decide(self, state):
        t = state["tools"]
        u = state["understanding"]
        payload = {
            "english_request": u.english_request,
            "source_question": state["question"],
            "operation": u.operation,
            "goals": u.goals,
            "requirements": u.requirements,
            "task_types": u.task_types,
            "conversation": t.context(),
            "catalogue_categories": self.cat.categories,
            "relevant_schemas": {c: self.cat.specs[c] for c in u.categories if c in self.cat.specs},
            "identity_hints": self.cat.discover(state["question"] + " " + u.english_request),
            "observations": t.observations[-7:],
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
                        }
                    ),
                }
            )
        if hasattr(self.actor, "choose"):
            available = []
            for cls in get_args(Action):
                tool = cls.model_fields["tool"].annotation.__args__[0]
                if tool == "compare" and (
                    "compare" not in u.task_types
                    or len([r for r in t.session.results.values() if r["kind"] == "search"]) < 2
                ):
                    continue
                if tool == "rank" and ("rank" not in u.task_types or not t.session.results):
                    continue
                if tool in {"details", "finish"} and not (t.session.results or t.policy_read):
                    continue
                available.append(cls)
            decision, message = self.actor.choose(messages, available)
            messages.append(message)
        else:
            decision = self.actor.structured(AGENT, payload, Decision, "decide")
        return {
            "decision": decision,
            "rounds": state["rounds"] + 1,
            "draft": {},
            "proposal": None,
            "messages": messages,
            "trace": state["trace"]
            + [{"stage": "decide", "round": state["rounds"] + 1, "output": decision.model_dump()}],
        }

    def execute(self, state):
        tools = state["tools"]
        acts = state["decision"].actions
        feedback = list(state["feedback"])
        trace = list(state["trace"])
        count = state["tool_count"]
        messages = list(state.get("messages", []))

        def tool_message(output):
            if messages and messages[-1].get("tool_calls"):
                call = messages[-1]["tool_calls"][0]
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": json.dumps(output, ensure_ascii=False),
                    }
                )

        if any(isinstance(a, (Finish, Clarify)) for a in acts) and len(acts) != 1:
            return {
                "feedback": feedback + ["finish/clarify must be the only action in a decision"],
                "terminal": False,
            }
        for a in acts:
            if isinstance(a, (Finish, Clarify)):
                try:
                    draft = tools.finalize(a)
                    tools.verify(draft)
                    return {
                        "draft": draft,
                        "proposal": a,
                        "terminal": True,
                        "messages": messages,
                        "trace": trace
                        + [{"stage": "proposed_finish", "action": a.model_dump(), "draft": draft}],
                    }
                except (ValueError, KeyError, TypeError) as exc:
                    feedback.append(str(exc))
                    trace.append({"stage": "finish_error", "error": str(exc)})
                    tool_message({"error": str(exc)})
            elif count < self.max_tools:
                count += 1
                observation = tools.execute(a)
                tool_message(observation)
                trace.append({"stage": "tool", "action": a.model_dump(), "output": observation})
                if "error" in observation:
                    feedback.append(observation["error"])
                elif a.tool in {"search", "details", "rank", "compare"}:
                    # A model completion check may stop after sufficient evidence;
                    # small tool models need not emit an artificial finish call.
                    required = set(state["understanding"].task_types)
                    if ("rank" not in required or a.tool == "rank") and (
                        "compare" not in required or a.tool == "compare"
                    ):
                        heads = {}
                        for rid in tools.used:
                            record = tools.session.results[rid]
                            heads[record["goal"]] = rid
                        proposal = Finish(
                            tool="finish",
                            result_ids=list(heads.values()),
                            covered_goals=list(range(len(state["understanding"].goals))),
                        )
                        try:
                            draft = tools.finalize(proposal)
                            tools.verify(draft)
                            return {
                                "feedback": feedback,
                                "trace": trace
                                + [
                                    {
                                        "stage": "completion_candidate",
                                        "action": proposal.model_dump(),
                                    }
                                ],
                                "tool_count": count,
                                "terminal": True,
                                "messages": messages,
                                "draft": draft,
                                "proposal": proposal,
                            }
                        except (ValueError, KeyError, TypeError):
                            pass
        return {
            "feedback": feedback,
            "trace": trace,
            "tool_count": count,
            "terminal": False,
            "messages": messages,
        }

    def check(self, state):
        tools = state["tools"]
        p = state["proposal"]
        records = [tools.view(tools.session.results[rid]) for rid in p.result_ids]
        # Review final effective queries/evidence, including compare parents. No rewrites follow it.
        parent_ids = {rid for r in records for rid in r.get("parents", [])}
        parent_queries = [tools.view(tools.session.results[rid]) for rid in parent_ids]
        payload = {
            "original_question": state["question"],
            "english_request": state["understanding"].english_request,
            "goals": state["understanding"].goals,
            "requirements": state["understanding"].requirements,
            "effective_results": records,
            "parent_results": parent_queries,
            "selected_policy": {pid: self.cat.policy[pid] for pid in p.policy_sections},
            "unsupported_policy": p.unsupported_policy,
            "complete_policy_if_gap": self.cat.policy_text if p.unsupported_policy else "",
            "draft": state["draft"],
        }
        review = self.actor.structured(REVIEW, payload, Review, "review")
        messages = list(state.get("messages", []))
        if messages and messages[-1].get("tool_calls"):
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": messages[-1]["tool_calls"][0]["id"],
                    "content": json.dumps({"review": review.model_dump()}),
                }
            )
        trace = state["trace"] + [{"stage": "review", "output": review.model_dump()}]
        if review.complete:
            return {
                "terminal": True,
                "reviews": state["reviews"] + 1,
                "trace": trace,
                "messages": messages,
            }
        return {
            "terminal": False,
            "draft": {},
            "reviews": state["reviews"] + 1,
            "feedback": state["feedback"] + review.issues,
            "trace": trace,
            "messages": messages,
        }

    def finish(self, state):
        if state.get("terminal") and state.get("draft"):
            if state["draft"]["action"] == "answer" and isinstance(state.get("proposal"), Finish):
                if any(
                    state["tools"].session.results[rid]["kind"] == "compare"
                    for rid in state["proposal"].result_ids
                ):
                    state["tools"].session.compare_ids = []
                    state["tools"].session.pending = ""
            return {"answer": state["draft"]}
        t = state["tools"]
        ids = [t.session.pending] if t.session.pending and not state["reviews"] else []
        action = Clarify(
            tool="clarify", result_ids=ids, question="Please clarify the unresolved requirement."
        )
        return {
            "answer": t.finalize(action),
            "trace": state["trace"]
            + [
                {
                    "stage": "budget_exhausted",
                    "rounds": state["rounds"],
                    "tools": state["tool_count"],
                }
            ],
        }

    def respond(self, question, conversation_id="chat"):
        started = time.perf_counter()
        s = self.sessions.setdefault(conversation_id, Session())
        models = list({id(m): m for m in [self.understander, self.actor]}.values())
        starts = {id(m): len(m.calls) for m in models}
        before = self.state_context(s)
        trace = {}
        try:
            result = self.graph.invoke(
                {"question": question, "session": s}, config={"recursion_limit": 30}
            )
            out = result["answer"]
            trace = {
                "understanding": result["understanding"].model_dump(),
                "steps": result["trace"],
                "rounds": result["rounds"],
                "tool_count": result["tool_count"],
                "reviews": result["reviews"],
                "feedback": result["feedback"],
            }
            result["tools"].verify(out)
        except (ModelError, ValueError, KeyError, TypeError) as exc:
            out = empty(
                "I could not reliably complete this request. Please clarify the product or requirement.",
                "clarify",
            )
            trace = {"error": f"{type(exc).__name__}: {exc}"}
        s.history = (s.history + [question])[-3:]
        calls = [c for m in models for c in m.calls[starts[id(m)] :]]
        out.update(
            latency_ms=round((time.perf_counter() - started) * 1000, 3),
            tokens_in=sum(c.get("tokens_in", 0) for c in calls),
            tokens_out=sum(c.get("tokens_out", 0) for c in calls),
        )
        trace.update(
            question=question, state_before=before, state_after=self.state_context(s), calls=calls
        )
        return out, trace
