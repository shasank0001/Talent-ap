from shopagent.agent import Assistant
from shopagent.schema import (
    Decision,
    Filter,
    Finish,
    Inspect,
    Policy,
    Review,
    Search,
    TaskVerdict,
    Understanding,
)


class Fake:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.calls = []

    def structured(self, system, payload, schema, stage="agent"):
        self.calls.append({"stage": stage, "tokens_in": 0, "tokens_out": 0})
        x = next(self.outputs)
        assert isinstance(x, schema)
        return x


def test_graph_mixed_request_and_semantic_review(tools):
    model = Fake(
        [
            Understanding(
                english_request="OtherGo kettle price and shipping",
                operation="new",
                goals=["product price", "shipping"],
                task_types=["lookup", "policy"],
            ),
            Decision(
                actions=[
                    Search(
                        tool="search",
                        category="Electric Kettles",
                        line="OtherGo",
                        intent="lookup",
                        goal=0,
                    )
                ]
            ),
            Decision(actions=[Policy(tool="policy", goal=1)]),
            Decision(
                actions=[
                    Finish(
                        tool="finish",
                        result_ids=["r1"],
                        policy_sections=["1.1"],
                        covered_goals=[0, 1],
                    )
                ]
            ),
            Review(
                tasks=[
                    TaskVerdict(
                        task_id=t,
                        faithful=True,
                        evidence_ids=["r1"] if t == "t1" else ["policy:1.1"],
                    )
                    for t in ["t1", "t2"]
                ],
            ),
        ]
    )
    app = Assistant(tools.cat.path, model, model)
    answer, trace = app.respond("OtherGo kettle price and shipping")
    assert answer["action"] == "answer"
    assert answer["stated_prices"][0]["price_inr"] == 800
    assert answer["cited_policy_sections"] == ["1.1"]
    assert trace["reviews"] == 1 and trace["rounds"] == 3


def test_review_rejection_causes_bounded_correction(tools):
    model = Fake(
        [
            Understanding(
                english_request="kettles at least 1.5 L", operation="new", goals=["show kettles"]
            ),
            Decision(actions=[Search(tool="search", category="Electric Kettles")]),
            Review(
                tasks=[
                    TaskVerdict(
                        task_id="t1",
                        faithful=False,
                        blockers=["capacity minimum omitted"],
                    )
                ],
            ),
            Decision(
                actions=[
                    Search(
                        tool="search",
                        category="Electric Kettles",
                        filters=[
                            Filter(
                                field="capacity_l", op="gte", value=1.5, evidence="at least 1.5 L"
                            )
                        ],
                    )
                ]
            ),
            Review(tasks=[TaskVerdict(task_id="t1", faithful=True, evidence_ids=["r2"])]),
        ]
    )
    app = Assistant(tools.cat.path, model, model)
    answer, trace = app.respond("kettles at least 1.5 L")
    assert "A" not in answer["cited_product_ids"]
    assert trace["reviews"] == 2


def test_tool_limit_stops_repeated_operations(tools):
    model = Fake(
        [Understanding(english_request="show kettles", operation="new", goals=["show kettles"])]
        + [Decision(actions=[Inspect(tool="schema", category="Electric Kettles")])] * 2
    )
    app = Assistant(tools.cat.path, model, model, max_rounds=2)
    answer, trace = app.respond("show kettles")
    assert answer["action"] == "clarify"
    assert any(s["stage"] == "budget_exhausted" for s in trace["steps"])


def test_native_tool_schemas_are_inlined():
    from shopagent.model import inline_schema
    from shopagent.schema import Search

    schema = inline_schema(Search.model_json_schema())
    assert "$defs" not in schema
    assert "field" in schema["properties"]["filters"]["items"]["properties"]
    assert "$ref" not in str(schema)
