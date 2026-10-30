"""Safety/decision tests use synthetic fixtures and never need a running model."""

import json
from dataclasses import replace

import pytest

from shopping.catalogue import Catalogue
from shopping.config import Settings
from shopping.engine import ShoppingAssistant
from shopping.llm import ModelError
from shopping.normalization import canonicalize
from shopping.schema import Constraint, Conversation, PolicySelection, QueryPlan, Target


class FakeModel:
    def __init__(self, replies=()):
        self.replies = iter(replies)
        self.calls = []

    def structured(self, system, user, schema):
        self.calls.append({"tokens_in": 10, "tokens_out": 5})
        value = next(self.replies)
        if isinstance(value, Exception):
            raise value
        return value


@pytest.fixture
def settings(tmp_path):
    rows = [
        {
            "product_id": "A",
            "title": "Acme CloudGo Running Shoes - Blue",
            "brand": "Acme",
            "category": "Footwear",
            "sub_category": "Running Shoes",
            "attributes": {"colour": "blue", "material": "cotton", "water_resistant": False},
            "price_inr": 500,
            "mrp_inr": 700,
            "stock_status": "out_of_stock",
            "rating": None,
            "review_count": 0,
        },
        {
            "product_id": "B",
            "title": "Acme CloudGo Running Shoes - Green",
            "brand": "Acme",
            "category": "Footwear",
            "sub_category": "Running Shoes",
            "attributes": {"colour": "green", "material": "cotton blend", "water_resistant": True},
            "price_inr": 800,
            "mrp_inr": 900,
            "stock_status": "low_stock",
            "rating": 4.0,
            "review_count": 10,
        },
        {
            "product_id": "C",
            "title": "Acme GlideFit Running Shoes - Navy",
            "brand": "Acme",
            "category": "Footwear",
            "sub_category": "Running Shoes",
            "attributes": {"colour": "navy", "material": "cotton"},
            "price_inr": 600,
            "mrp_inr": 700,
            "stock_status": "in_stock",
            "rating": 4.5,
            "review_count": 10,
        },
        {
            "product_id": "D",
            "title": "Acme PearlGo Lip Balm",
            "brand": "Acme",
            "category": "Beauty",
            "sub_category": "Lip Balm",
            "attributes": {"pack_of": 1},
            "price_inr": 100,
            "mrp_inr": 120,
            "stock_status": "in_stock",
            "rating": None,
            "review_count": 0,
        },
        {
            "product_id": "E",
            "title": "Acme PearlGo Lip Balm",
            "brand": "Acme",
            "category": "Beauty",
            "sub_category": "Lip Balm",
            "attributes": {"pack_of": 2},
            "price_inr": 180,
            "mrp_inr": 200,
            "stock_status": "in_stock",
            "rating": None,
            "review_count": 0,
        },
    ]
    (tmp_path / "catalogue.jsonl").write_text("\n".join(map(json.dumps, rows)))
    (tmp_path / "policy.md").write_text(
        "## 2. Shipping\n### 2.1 Charges\nFree on orders of ₹499 or more.\n## 3. Warranty\n### 3.1 Brand warranty\nIf warranty_months is absent there is no brand warranty.\n"
    )
    return replace(Settings(), data_dir=tmp_path)


def decision(settings, plan):
    app = ShoppingAssistant(settings, FakeModel())
    trace = {}
    result = app.answer_products(plan, trace)
    app.verify(result)
    return result, trace


def test_price_ambiguity_does_not_select_top_one(settings):
    result, trace = decision(settings, QueryPlan(brand="Acme", product_line="cloud go"))
    assert result["action"] == "clarify"
    assert set(result["cited_product_ids"]) == {"A", "B"}
    assert trace["reason"] == "requested_values_differ"


def test_identical_title_different_pack_is_ambiguous(settings):
    result, _ = decision(settings, QueryPlan(product_line="PearlGo"))
    assert result["action"] == "clarify"
    assert "pack_of: 1" in result["answer_text"]
    assert "pack_of: 2" in result["answer_text"]


def test_options_do_not_require_unique_match(settings):
    result, _ = decision(settings, QueryPlan(intent="browse", sub_category="Running Shoes"))
    assert result["action"] == "answer"
    assert len(result["cited_product_ids"]) == 3


def test_cheapest_applies_stock_filter_before_minimum(settings):
    result, _ = decision(
        settings,
        QueryPlan(
            intent="cheapest",
            sub_category="Running Shoes",
            constraints=[Constraint(field="stock_status", value="available")],
        ),
    )
    assert result["stated_prices"] == [{"product_id": "C", "price_inr": 600}]


def test_exact_colour_does_not_include_navy(settings):
    result, _ = decision(
        settings,
        QueryPlan(
            sub_category="Running Shoes", constraints=[Constraint(field="colour", value="blue")]
        ),
    )
    assert result["cited_product_ids"] == ["A"]


def test_exact_material_does_not_include_blend(settings):
    cat = Catalogue(settings.data_dir)
    matches, _ = cat.search(
        QueryPlan(
            sub_category="Running Shoes", constraints=[Constraint(field="material", value="cotton")]
        )
    )
    assert {r["product_id"] for r in matches} == {"A", "C"}


@pytest.mark.parametrize(
    "line,colour,expected",
    [("CloudGo", "blue", "answer"), ("CloudGo", "green", "answer"), ("GlideFit", "navy", "refuse")],
)
def test_false_true_and_unknown_are_distinct(settings, line, colour, expected):
    result, _ = decision(
        settings,
        QueryPlan(
            product_line=line,
            constraints=[Constraint(field="colour", value=colour)],
            requested_fields=["water_resistant"],
        ),
    )
    assert result["action"] == expected
    if expected == "answer":
        assert result["stated_facts"][0]["value"] is (colour == "green")


def test_unknown_brand_never_drops_to_category_match(settings):
    result, trace = decision(settings, QueryPlan(brand="Nike", sub_category="Running Shoes"))
    assert result["action"] == "refuse"
    assert trace["search"]["errors"] == ["unresolved_brand"]


def test_stock_lookup_keeps_out_of_stock_item(settings):
    result, _ = decision(
        settings,
        QueryPlan(
            product_line="CloudGo",
            constraints=[Constraint(field="colour", value="blue")],
            requested_fields=["stock_status"],
        ),
    )
    assert result["action"] == "answer"
    assert result["stated_facts"][0]["value"] == "out_of_stock"


def test_shared_requested_value_answers_without_clarification(settings):
    result, _ = decision(
        settings, QueryPlan(product_line="PearlGo", requested_fields=["stock_status"])
    )
    assert result["action"] == "answer"
    assert len(result["cited_product_ids"]) == 2


def test_warranty_exception_is_policy_grounded(settings):
    result, _ = decision(
        settings, QueryPlan(product_line="GlideFit", requested_fields=["warranty_months"])
    )
    assert result["action"] == "answer"
    assert result["cited_policy_sections"] == ["3.1"]
    assert result["stated_facts"] == []


def test_comparison_contains_both_prices(settings):
    result, _ = decision(
        settings,
        QueryPlan(
            intent="compare",
            product_line="CloudGo",
            targets=[
                Target(constraints=[Constraint(field="colour", value="blue")]),
                Target(constraints=[Constraint(field="colour", value="green")]),
            ],
        ),
    )
    assert result["action"] == "answer"
    assert {p["product_id"] for p in result["stated_prices"]} == {"A", "B"}


def test_budget_boundary_is_strict(settings):
    result, _ = decision(
        settings,
        QueryPlan(intent="browse", constraints=[Constraint(field="price_inr", op="lt", value=100)]),
    )
    assert result["action"] == "refuse"


def test_numeric_equality_accepts_llm_floats(settings):
    cat = Catalogue(settings.data_dir)
    matches, _ = cat.search(QueryPlan(constraints=[Constraint(field="pack_of", value=2.0)]))
    assert [r["product_id"] for r in matches] == ["E"]


def test_unsupported_model_budget_is_not_accepted(settings):
    cat = Catalogue(settings.data_dir)
    plan, repairs = canonicalize(
        QueryPlan(
            product_line="CloudGo",
            constraints=[Constraint(field="price_inr", op="lt", value=1000, evidence="kitne ka")],
        ),
        "CloudGo kitne ka",
        cat,
        None,
    )
    assert plan.constraints == []
    assert "removed_unevidenced_numeric_filter:price_inr" in repairs


def test_known_line_mislabelled_as_brand_is_repaired(settings):
    cat = Catalogue(settings.data_dir)
    plan, _ = canonicalize(
        QueryPlan(brand="PearlGo", product_line="PearlGo"), "PearlGo lip balm price", cat, None
    )
    assert plan.brand == ""
    assert plan.product_line == "PearlGo"


def test_unknown_real_brand_is_preserved(settings):
    cat = Catalogue(settings.data_dir)
    plan, _ = canonicalize(
        QueryPlan(brand="Nike", sub_category="Running Shoes"), "Nike running shoes", cat, None
    )
    assert plan.brand == "Nike"
    assert cat.search(plan)[0] == []


def test_follow_up_retains_prior_fields_and_replaces_colour():
    state = Conversation()
    state.update(
        QueryPlan(
            sub_category="Running Shoes",
            constraints=[
                Constraint(field="colour", value="blue"),
                Constraint(field="material", value="cotton"),
            ],
            requested_fields=["stock_status"],
        )
    )
    merged = state.update(
        QueryPlan(
            follow_up=True,
            constraints=[Constraint(field="colour", value="green")],
            requested_fields=[],
        )
    )
    assert merged.requested_fields == ["stock_status"]
    assert {c.field: c.value for c in merged.constraints} == {
        "colour": "green",
        "material": "cotton",
    }
    reset = state.update(QueryPlan(sub_category="Lip Balm", follow_up=False))
    assert reset.constraints == []
    assert reset.sub_category == "Lip Balm"


def test_policy_is_quoted_and_unsupported_policy_is_refused(settings):
    model = FakeModel(
        [
            QueryPlan(route="policy"),
            PolicySelection(sections=["2.1"]),
            QueryPlan(route="policy"),
            PolicySelection(unsupported=True),
        ]
    )
    app = ShoppingAssistant(settings, model)
    answer, _ = app.respond("Shipping charges?")
    assert answer["answer_text"] == "Free on orders of ₹499 or more. [Policy 2.1]"
    assert answer["tokens_in"] == 20
    gap, _ = app.respond("EMI?")
    assert gap["action"] == "refuse"
    assert gap["cited_policy_sections"] == []


def test_model_failure_returns_explicit_non_guess(settings):
    app = ShoppingAssistant(settings, FakeModel([ModelError("timeout")]))
    answer, trace = app.respond("shoes")
    assert answer["action"] == "refuse"
    assert trace["reason"] == "model_error"
    assert answer["stated_prices"] == []


def test_verifier_rejects_wrong_price(settings):
    app = ShoppingAssistant(settings, FakeModel())
    result = app.render([app.catalogue.by_id["A"]], ["price_inr"], "answer")
    result["stated_prices"][0]["price_inr"] = 999
    with pytest.raises(ValueError, match="Price verification"):
        app.verify(result)
