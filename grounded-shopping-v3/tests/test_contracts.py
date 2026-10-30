"""Contract regressions over synthetic data, independent of benchmark wording/IDs."""

import copy

import pytest
from test_graph import Fake

from shopagent.agent import Assistant
from shopagent.model import ModelError
from shopagent.schema import (
    Clarify,
    Decision,
    Details,
    Filter,
    Finish,
    Policy,
    RequirementEdit,
    Review,
    Search,
    TaskIntent,
    TaskVerdict,
    Understanding,
)
from shopagent.tools import Session, Tools


def verdict(faithful=True, issues=None):
    return Review(
        tasks=[TaskVerdict(task_id="t1", faithful=faithful, evidence_ids=["r1"])],
        issues=issues or [],
    )


def understanding(operation="new", edits=None):
    return Understanding(
        english_request="Show glass kettles",
        operation=operation,
        goals=["Find glass kettles"],
        edits=edits or [],
    )


def test_supported_empty_search_is_terminal(tools):
    model = Fake(
        [
            understanding(),
            Decision(
                actions=[
                    Search(
                        tool="search",
                        category="Electric Kettles",
                        filters=[
                            Filter(field="material", op="eq", value="copper", evidence="copper")
                        ],
                    )
                ]
            ),
            verdict(),
        ]
    )
    app = Assistant(tools.cat.path, model, model)
    answer, trace = app.respond("Show copper kettles")
    assert answer["action"] == "refuse"
    assert trace["rounds"] == 1 and trace["state_committed"]
    assert not any(s["stage"] == "budget_exhausted" for s in trace["steps"])


def test_inconsistent_review_cannot_commit_state(tools):
    model = Fake(
        [
            understanding(),
            Decision(actions=[Search(tool="search", category="Electric Kettles")]),
            verdict(issues=["material requirement omitted"]),
        ]
    )
    app = Assistant(tools.cat.path, model, model, max_rounds=1)
    before = copy.deepcopy(app.sessions.setdefault("chat", Session()))
    answer, trace = app.respond("Show glass kettles")
    assert answer["action"] == "clarify" and not trace["state_committed"]
    assert app.sessions["chat"] == before
    assert trace["proposed_state"]["active_results"]
    assert trace["state_after"]["active_results"] == []


def test_review_must_cover_exact_task_ids(tools):
    wrong = Review(tasks=[TaskVerdict(task_id="invented", faithful=True)])
    model = Fake(
        [
            understanding(),
            Decision(actions=[Search(tool="search", category="Electric Kettles")]),
            wrong,
        ]
    )
    app = Assistant(tools.cat.path, model, model, max_rounds=1)
    _, trace = app.respond("Show glass kettles")
    assert not trace["state_committed"]
    assert "every task ID" in " ".join(trace["feedback"])


def test_previous_turn_sku_remains_usable(tools):
    first = tools.execute(Search(tool="search", category="Electric Kettles", line="OtherGo"))
    second = Tools(tools.cat, tools.session, understanding("refine"), "that one")
    result = second.execute(
        Search(tool="search", category="Electric Kettles", product_id="D", base=first["id"])
    )
    assert result["count"] == 1 and result["examples"][0]["product_id"] == "D"


def test_unseen_sku_is_rejected(tools):
    result = tools.execute(Search(tool="search", category="Electric Kettles", product_id="D"))
    assert "not supplied or discovered" in result["error"]


def test_unknown_field_is_error_not_verified_empty(tools):
    tools.evidence += " solar powered"
    result = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[Filter(field="solar_powered", op="eq", value=True, evidence="solar powered")],
        )
    )
    assert "Unknown filter field" in result["error"] and "count" not in result
    assert tools.session.results == {}


def test_invalid_operator_on_boolean_is_error(tools):
    tools.evidence += " water resistant"
    result = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[
                Filter(field="water_resistant", op="gt", value=True, evidence="water resistant")
            ],
        )
    )
    assert "error" in result and "count" not in result


def test_wrong_reference_kind_has_repair_choices(tools):
    tools.execute(Search(tool="search", category="Electric Kettles"))
    result = tools.execute(Details(tool="details", result_id="A", fields=["price_inr"]))
    assert "not a product SKU" in result["error"]
    assert result["valid_result_ids"] == ["r1"]


def test_invalid_goal_is_rejected_before_work(tools):
    result = tools.execute(Search(tool="search", category="Electric Kettles", goal=9))
    assert "Invalid goal" in result["error"] and not tools.session.results


def test_policy_read_does_not_complete_mixed_goal(tools):
    tools.u.tasks = [
        TaskIntent(kind="browse", description="product"),
        TaskIntent(kind="policy", description="delivery"),
    ]
    result = tools.execute(Search(tool="search", category="Electric Kettles", goal=0))
    tools.execute(Policy(tool="policy", goal=1))
    with pytest.raises(ValueError, match="Missing tool evidence|no supporting sections"):
        tools.finalize(Finish(tool="finish", result_ids=[result["id"]], covered_goals=[0, 1]))
    out = tools.finalize(
        Finish(
            tool="finish", result_ids=[result["id"]], policy_sections=["1.1"], covered_goals=[0, 1]
        )
    )
    assert out["cited_policy_sections"] == ["1.1"]


def test_replace_and_remove_constraints_are_explicit():
    state = Session()
    u = understanding(
        edits=[RequirementEdit(op="add", text="budget below 900", source_quote="below 900")]
    )
    Assistant.apply_edits(state, u, "kettles below 900")
    assert list(state.constraints) == ["c1"]
    u = understanding(
        "refine",
        [
            RequirementEdit(
                op="replace", constraint_id="c1", text="budget below 700", source_quote="700"
            )
        ],
    )
    Assistant.apply_edits(state, u, "make it 700")
    assert state.requirements == ["budget below 700"] and list(state.constraints) == ["c1"]
    Assistant.apply_edits(
        state,
        understanding(
            "refine", [RequirementEdit(op="remove", constraint_id="c1", source_quote="no budget")]
        ),
        "no budget now",
    )
    assert state.constraints == {} and state.requirements == []


def test_nonliteral_edit_provenance_is_flagged_for_semantic_review():
    state = Session()
    Assistant.apply_edits(
        state,
        understanding(edits=[RequirementEdit(op="add", text="glass", source_quote="invented")]),
        "kettles",
    )
    assert not state.constraints["c1"]["source_quote_verified"]


def test_inherited_filters_retain_provenance(tools):
    r = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[Filter(field="capacity_l", op="gte", value=1.5, evidence="at least 1.5 L")],
        )
    )
    second = Tools(tools.cat, tools.session, understanding("refine"), "now under 750")
    result = second.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            base=r["id"],
            filters=[Filter(field="price_inr", op="lt", value=750, evidence="under 750")],
        )
    )
    assert {r["product_id"] for r in result["examples"]} == {"B", "C"}
    assert len(result["query"]["filters"]) == 2
    third = Tools(tools.cat, tools.session, understanding("refine"), "any capacity")
    result = third.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            base=result["id"],
            remove_fields=["capacity_l"],
        )
    )
    assert {r["product_id"] for r in result["examples"]} == {"A", "B", "C"}


def test_clarification_is_semantically_reviewed(tools):
    model = Fake(
        [
            understanding(),
            Decision(actions=[Clarify(tool="clarify", question="Which kettle?")]),
            Review(tasks=[TaskVerdict(task_id="t1", faithful=True)]),
        ]
    )
    app = Assistant(tools.cat.path, model, model)
    out, trace = app.respond("That one please")
    assert out["action"] == "clarify" and trace["reviews"] == 1 and trace["state_committed"]


def test_handled_model_error_preserves_earlier_steps_and_rolls_back(tools):
    class Broken(Fake):
        def structured(self, *args, **kwargs):
            if len(self.calls) >= 2:
                raise ModelError("test transport failure")
            return super().structured(*args, **kwargs)

    model = Broken(
        [understanding(), Decision(actions=[Search(tool="search", category="Electric Kettles")])]
    )
    app = Assistant(tools.cat.path, model, model)
    out, trace = app.respond("Show glass kettles")
    assert out["action"] == "clarify" and not trace["state_committed"]
    assert any(s["stage"] == "tool" for s in trace["steps"])
    assert trace["steps"][-1]["stage"] == "state_rollback"
    assert all("event_id" in s and "utc" in s for s in trace["steps"])


def test_model_logs_exact_requests_and_keeps_retry_snapshots(monkeypatch):
    import json

    from shopagent.model import Model

    output = understanding().model_dump_json()

    class Response:
        def __init__(self, finish):
            self.finish = finish

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [{"finish_reason": self.finish, "message": {"content": output}}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 7},
            }

    model = Model("test", "http://unused.invalid/v1")
    answers = iter([Response("length"), Response("stop")])
    monkeypatch.setattr(model.session, "post", lambda *a, **kw: next(answers))
    model.structured("system text", {"input": "original message"}, Understanding)
    assert len(model.calls) == 2
    assert len(model.calls[0]["request"]["messages"]) == 2
    assert len(model.calls[1]["request"]["messages"]) == 3
    assert json.loads(model.calls[0]["request"]["messages"][1]["content"]) == {
        "input": "original message"
    }
    assert all("response" in c and "utc" in c and "event_id" in c for c in model.calls)


def test_typed_contract_preserves_numeric_strings_and_requires_same_operator(tools):
    u = understanding(
        edits=[
            RequirementEdit(
                op="add",
                text="at least 1.5 L",
                source_quote="at least 1.5 L",
                field="capacity_l",
                relation="gte",
                value="1.5",
                unit="l",
            )
        ]
    )
    Assistant.apply_edits(tools.session, u, "at least 1.5 L")
    tools.u = u
    bad = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[Filter(field="capacity_l", op="eq", value=1.5)],
        )
    )
    assert "Task contract" in bad["error"]
    good = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[Filter(field="capacity_l", op="gte", value=1.5)],
        )
    )
    assert good["count"] == 3


def test_nonliteral_filter_quote_is_warning_not_fact_validation(tools):
    out = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[
                Filter(field="capacity_l", op="gte", value=1.5, evidence="paraphrased requirement")
            ],
        )
    )
    assert out["count"] == 3 and out["evidence_warnings"]


def test_complete_source_membership_is_logged_without_sending_all_to_actor(tools):
    r = tools.execute(Search(tool="search", category="Electric Kettles"))
    assert tools.record(r["id"])["ids"] == ["A", "B", "C", "D"]
    assert "ids" not in r


def test_review_cannot_claim_unselected_evidence(tools):
    wrong = Review(tasks=[TaskVerdict(task_id="t1", faithful=True, evidence_ids=["r999"])])
    model = Fake(
        [
            understanding(),
            Decision(actions=[Search(tool="search", category="Electric Kettles")]),
            wrong,
        ]
    )
    app = Assistant(tools.cat.path, model, model, max_rounds=1)
    _, trace = app.respond("Show glass kettles")
    assert not trace["state_committed"]
    assert "unselected/unknown evidence" in " ".join(trace["feedback"])


def test_missing_comparison_target_retains_known_facts(tools):
    from shopagent.schema import Compare

    a = tools.execute(Search(tool="search", category="Electric Kettles", line="OtherGo"))
    b = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[Filter(field="material", op="eq", value="copper")],
        )
    )
    compared = tools.execute(
        Compare(tool="compare", result_ids=[a["id"], b["id"]], fields=["capacity_l"])
    )
    answer = tools.finalize(Finish(tool="finish", result_ids=[compared["id"]], covered_goals=[0]))
    assert answer["action"] == "refuse" and answer["stated_prices"][0]["price_inr"] == 800
    assert "Lowest price" not in answer["answer_text"]
    assert "capacity_l: 1.5" in answer["answer_text"]
