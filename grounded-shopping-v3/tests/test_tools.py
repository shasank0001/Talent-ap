import pytest

from shopagent.schema import Compare, Filter, Finish, Policy, Rank, Search


def test_minimum_operator_survives(tools):
    r = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            line="CloudGo",
            filters=[Filter(field="capacity_l", op="gte", value=1.5, evidence="at least 1.5 L")],
        )
    )
    assert r["count"] == 2
    assert r["query"]["filters"][0]["op"] == "gte"


def test_all_matches_ranked_not_display_slice(tools):
    r = tools.execute(Search(tool="search", category="Electric Kettles"))
    best = tools.execute(Rank(tool="rank", result_id=r["id"], field="price_inr", order="desc"))
    assert best["examples"][0]["product_id"] == "D"


def test_numeric_string_coercion_preserves_operator(tools):
    r = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[Filter(field="capacity_l", op="eq", value="1.5", evidence="1.5 L")],
        )
    )
    assert r["count"] == 2
    assert r["query"]["filters"][0]["value"] == 1.5


def test_unsupported_value_not_relaxed(tools):
    tools.evidence += " sapphire"
    r = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[Filter(field="material", op="eq", value="sapphire", evidence="sapphire")],
        )
    )
    assert r["count"] == 0


def test_unknown_and_known_facts_both_retained(tools):
    r = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            line="OtherGo",
            fields=["price_inr", "country_of_origin"],
            intent="lookup",
        )
    )
    out = tools.finalize(Finish(tool="finish", result_ids=[r["id"]], covered_goals=[0]))
    assert out["stated_prices"][0]["price_inr"] == 800
    assert out["action"] == "refuse" and "not specify" in out["answer_text"]


def test_two_distinct_comparison_targets_required(tools):
    r = tools.execute(Search(tool="search", category="Electric Kettles", line="OtherGo"))
    with pytest.raises(Exception):
        Compare(tool="compare", result_ids=[r["id"]])
    assert "error" in tools.execute(Compare(tool="compare", result_ids=[r["id"], r["id"]]))


def test_pending_comparison_cannot_finish_as_lookup(tools):
    a = tools.execute(Search(tool="search", category="Electric Kettles", line="CloudGo"))
    b = tools.execute(Search(tool="search", category="Electric Kettles", line="OtherGo"))
    comp = tools.execute(Compare(tool="compare", result_ids=[a["id"], b["id"]]))
    assert comp["status"] == "ambiguous_target"
    assert tools.session.pending == a["id"]
    with pytest.raises(ValueError, match="pending comparison"):
        tools.finalize(Finish(tool="finish", result_ids=[b["id"]], covered_goals=[0]))
    tools.u.operation = "resolve"
    reply = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            base=a["id"],
            filters=[Filter(field="capacity_l", op="eq", value=1.5, evidence="1.5 L")],
        )
    )
    assert tools.session.compare_ids == [reply["id"], b["id"]]
    done = tools.execute(Compare(tool="compare", result_ids=tools.session.compare_ids))
    out = tools.finalize(Finish(tool="finish", result_ids=[done["id"]], covered_goals=[0]))
    assert set(out["cited_product_ids"]) == {"B", "D"}
    assert "Lowest price" in out["answer_text"]


def test_policy_cannot_be_claimed_unread(tools):
    with pytest.raises(ValueError, match="Read the complete policy"):
        tools.finalize(Finish(tool="finish", unsupported_policy=True, covered_goals=[0]))
    tools.execute(Policy(tool="policy"))
    out = tools.finalize(Finish(tool="finish", policy_sections=["1.1"], covered_goals=[0]))
    assert out["action"] == "answer" and out["cited_policy_sections"] == ["1.1"]


def test_final_verification_catches_wrong_price(tools):
    r = tools.execute(Search(tool="search", category="Electric Kettles", line="OtherGo"))
    out = tools.finalize(Finish(tool="finish", result_ids=[r["id"]], covered_goals=[0]))
    out["stated_prices"][0]["price_inr"] = 1
    with pytest.raises(ValueError, match="Price integrity"):
        tools.verify(out)


def test_unseen_paraphrase_does_not_overrule_correct_category(tools):
    tools.question = "bijli wali ketli dikhao"
    r = tools.execute(Search(tool="search", category="Electric Kettles"))
    assert r["count"] == 4


def test_negative_filter_preserves_unknown(tools):
    tools.evidence += " not water resistant"
    r = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[
                Filter(
                    field="water_resistant", op="eq", value=False, evidence="not water resistant"
                )
            ],
        )
    )
    assert [p["product_id"] for p in r["examples"]] == ["A"]


def test_ranges_preserved(tools):
    tools.evidence += " between 1.5 L and 2 L"
    r = tools.execute(
        Search(
            tool="search",
            category="Electric Kettles",
            filters=[
                Filter(field="capacity_l", op="gte", value=1.5, evidence="between 1.5 L and 2 L"),
                Filter(field="capacity_l", op="lte", value=2, evidence="between 1.5 L and 2 L"),
            ],
        )
    )
    assert r["count"] == 3


def test_numeric_integer_float_equality(tools):
    assert tools.cat.matches(
        {"price_inr": 600, "attributes": {}}, {"field": "price_inr", "op": "eq", "value": 600.0}
    )
    assert not tools.cat.matches(
        {"price_inr": 600, "attributes": {}}, {"field": "price_inr", "op": "ne", "value": 600.0}
    )
