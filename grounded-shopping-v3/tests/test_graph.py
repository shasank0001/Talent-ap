from shopagent.agent import Assistant
from shopagent.schema import (
    Decision,
    Filter,
    Finish,
    Inspect,
    Policy,
    Review,
    Search,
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
            Review(complete=True),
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
            Review(complete=False, issues=["capacity minimum omitted"]),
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
            Review(complete=True),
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
    assert trace["steps"][-1]["stage"] == "budget_exhausted"


def test_native_tool_schemas_are_inlined():
    from shopagent.model import inline_schema
    from shopagent.schema import Search

    schema = inline_schema(Search.model_json_schema())
    assert "$defs" not in schema
    assert "field" in schema["properties"]["filters"]["items"]["properties"]
    assert "$ref" not in str(schema)
