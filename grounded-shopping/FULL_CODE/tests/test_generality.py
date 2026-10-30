"""Behavioural invariants that must hold for any wording, not for specific benchmark questions."""

import json
from dataclasses import replace

import pytest
from pydantic import ValidationError
from test_engine import FakeModel

from shopping.catalogue import Catalogue
from shopping.config import Settings
from shopping.engine import ShoppingAssistant
from shopping.lexicon import Lexicon
from shopping.llm import ModelError
from shopping.normalization import canonicalize
from shopping.schema import Constraint, Conversation, Extraction, QueryPlan, Target


def kettle(pid, line, capacity, price, material, colour="white"):
    return {
        "product_id": pid,
        "title": f"Acme {line} Electric Kettle {capacity} L - {colour.title()}",
        "brand": "Acme",
        "category": "Small Appliances",
        "sub_category": "Electric Kettles",
        "attributes": {"capacity_l": capacity, "material": material, "colour": colour},
        "price_inr": price,
        "mrp_inr": price + 100,
        "stock_status": "in_stock",
        "rating": None,
        "review_count": 0,
    }


@pytest.fixture
def store(tmp_path):
    rows = [
        kettle("K1", "CloudGo", 1.0, 400, "plastic"),
        kettle("K2", "CloudGo", 1.5, 600, "stainless steel"),
        kettle("K3", "CloudGo", 2.0, 800, "glass"),
        kettle("K4", "OtherGo", 1.5, 700, "glass"),
        {
            "product_id": "B1",
            "title": "Acme Carry Laptop Backpack - Black",
            "brand": "Acme",
            "category": "Bags",
            "sub_category": "Backpacks",
            "attributes": {"colour": "black", "fits_laptop_upto_in": 15.6},
            "price_inr": 900,
            "mrp_inr": 1000,
            "stock_status": "in_stock",
            "rating": None,
            "review_count": 0,
        },
    ]
    (tmp_path / "catalogue.jsonl").write_text("\n".join(map(json.dumps, rows)))
    (tmp_path / "policy.md").write_text(
        "## 2. Shipping\n### 2.1 Charges\nFree on orders of ₹499 or more.\n"
    )
    return replace(Settings(), data_dir=tmp_path)


def test_minimum_bound_survives_unit_normalisation(store):
    cat = Catalogue(store.data_dir)
    plan = QueryPlan(sub_category="Electric Kettles", intent="browse")
    plan, _ = canonicalize(plan, "kettles with capacity at least 1.5 L", cat, None)
    bound = [c for c in plan.constraints if c.field == "capacity_l"]
    assert [(c.op, c.value) for c in bound] == [("gte", 1.5)]
    matches, _ = cat.search(plan)
    assert {r["product_id"] for r in matches} == {"K2", "K3", "K4"}


def test_existing_validated_bound_is_not_replaced_by_equality(store):
    cat = Catalogue(store.data_dir)
    plan = QueryPlan(
        sub_category="Electric Kettles",
        constraints=[Constraint(field="capacity_l", op="gte", value=1.5, evidence="1.5 L")],
    )
    plan, _ = canonicalize(plan, "1.5 L kettle", cat, None)
    assert [(c.op, c.value) for c in plan.constraints if c.field == "capacity_l"] == [("gte", 1.5)]


def test_negated_material_becomes_an_exclusion(store):
    cat = Catalogue(store.data_dir)
    plan = QueryPlan(sub_category="Electric Kettles", intent="browse")
    plan, _ = canonicalize(plan, "kettle dikhao, plastic nahi chahiye", cat, None)
    matches, _ = cat.search(plan)
    assert "K1" not in {r["product_id"] for r in matches}
    assert {"K2", "K3"} <= {r["product_id"] for r in matches}


def test_unknown_value_never_satisfies_an_exclusion(store):
    row = {"attributes": {}, "price_inr": 1}
    assert not Catalogue.matches(row, Constraint(field="material", op="ne", value="PVC"))


def test_policy_phrase_with_named_product_still_runs_the_parser(store):
    model = FakeModel([Extraction(route="product", sub_category="Electric Kettles")])
    app = ShoppingAssistant(store, model)
    _, trace = app.respond("CloudGo kettle ka shipping weight aur price?")
    assert not trace.get("parser_skipped_for_policy")
    assert len(model.calls) == 1


def test_paraphrased_type_is_supported_when_model_description_matches(store):
    model = FakeModel(
        [
            Extraction(
                intent="browse", sub_category="Electric Kettles", product_type="electric kettle"
            )
        ]
    )
    answer, trace = ShoppingAssistant(store, model).respond(
        "bijli se paani garam karne wala dikhao"
    )
    assert not trace["effective_plan"]["unsupported_product"]
    assert answer["action"] == "answer"


def test_named_unsold_class_is_refused_but_its_accessory_is_not(store):
    cat = Catalogue(store.data_dir)
    assert cat.lexicon.not_sold_class("smart tv 43 inch") == "televisions"
    assert cat.lexicon.not_sold_class("laptop backpack 15.6 inch") == ""


def test_comparison_variant_reply_keeps_the_other_target(store):
    app = ShoppingAssistant(store, FakeModel())
    conversation = Conversation(
        plan=QueryPlan(
            intent="compare",
            sub_category="Electric Kettles",
            targets=[Target(product_line="CloudGo"), Target(product_line="OtherGo")],
        ),
        pending_ids=["K1", "K2", "K3"],
        pending_target=0,
    )
    reply = QueryPlan(
        operation="resolve_variant",
        constraints=[Constraint(field="capacity_l", value=1.5, evidence="1.5 L")],
    )
    plan = app.resolve_comparison_target(conversation, reply)
    result = app.answer_products(plan, {})
    assert result["action"] == "answer"
    assert set(result["cited_product_ids"]) == {"K2", "K4"}


def test_policy_selection_schema_only_allows_real_sections(store):
    app = ShoppingAssistant(store, FakeModel())
    with pytest.raises(ValidationError):
        app.policy_schema(sections=["9.9"])
    assert app.policy_schema(sections=["2.1"]).sections == ["2.1"]


def test_catalogue_value_is_a_filter_without_hand_written_rules(store):
    cat = Catalogue(store.data_dir)
    plan = QueryPlan(sub_category="Electric Kettles", intent="browse")
    plan, _ = canonicalize(plan, "glass kettle dikhao", cat, None)
    assert ("material", "glass") in {(c.field, c.value) for c in plan.constraints}


def test_identity_name_is_not_read_as_a_value(store):
    cat = Catalogue(store.data_dir)
    plan = QueryPlan(sub_category="Electric Kettles", product_line="CloudGo")
    plan, _ = canonicalize(plan, "acme cloudgo kettle price", cat, None)
    assert plan.product_line == "CloudGo"
    assert not [c for c in plan.constraints if c.field == "material"]


def test_product_noun_is_not_read_as_a_negation(store):
    cat = Catalogue(store.data_dir)
    assert "mat" not in cat.lexicon.terms("negation_terms")


def test_acronym_values_are_indexed(tmp_path):
    row = kettle("K9", "CloudGo", 1.0, 400, "TPE")
    (tmp_path / "catalogue.jsonl").write_text(json.dumps(row))
    cat = Catalogue(tmp_path)
    assert "tpe" in cat.value_index["Electric Kettles"]


def test_product_type_words_are_not_feature_questions():
    lexicon = Lexicon([{"sub_category": c, "attributes": {}} for c in ("Face Wash", "Kurtas")])
    assert "care" not in lexicon.requested_fields("face wash price", {"care"})
    assert "care" in lexicon.requested_fields("kurta washing machine me dho sakte", {"care"})


def test_feature_absent_from_category_is_still_requested(store):
    cat = Catalogue(store.data_dir)
    assert "water_resistant" in cat.lexicon.requested_fields("speaker paani me chalega?", set())


def test_yes_no_about_named_item_requests_the_value(store):
    cat = Catalogue(store.data_dir)
    plan = QueryPlan(sub_category="Electric Kettles", product_line="CloudGo", intent="lookup")
    plan, _ = canonicalize(plan, "cloudgo kettle glass hai?", cat, None)
    # material is a variant field, so it still selects the variant.
    assert ("material", "glass") in {(c.field, c.value) for c in plan.constraints}


def test_new_search_does_not_inherit_a_ranking_intent(store):
    model = FakeModel(
        [
            Extraction(intent="cheapest", sub_category="Electric Kettles"),
            Extraction(intent="cheapest", sub_category="Backpacks"),
        ]
    )
    app = ShoppingAssistant(store, model)
    app.respond("sabse sasti kettle", "c1")
    _, trace = app.respond("black backpack kitne ka hai", "c1")
    assert trace["effective_plan"]["intent"] != "cheapest"


@pytest.mark.parametrize(
    "text",
    [
        "kettle at least 1.5 l under 1000",
        "kettle under 1000, at least 1.5 litre",
        "kam se kam 1.5 litre ki kettle chahiye, 1000 ke andar",
        "1.5 l or more kettle, 1000 se kam",
    ],
)
def test_each_bound_takes_only_the_comparison_word_beside_it(store, text):
    cat = Catalogue(store.data_dir)
    plan, _ = canonicalize(QueryPlan(sub_category="Electric Kettles"), text, cat, None)
    bounds = {c.field: (c.op, c.value) for c in plan.constraints}
    assert bounds == {"capacity_l": ("gte", 1.5), "price_inr": ("lt", 1000.0)}


@pytest.mark.parametrize(
    "text",
    ["glass kettle, not plastic", "glass wali kettle chahiye, plastic wali nahi"],
)
def test_negation_excludes_only_the_value_it_modifies(store, text):
    cat = Catalogue(store.data_dir)
    plan, _ = canonicalize(QueryPlan(sub_category="Electric Kettles"), text, cat, None)
    matches, _ = cat.search(plan)
    assert {r["product_id"] for r in matches} == {"K3", "K4"}


@pytest.mark.parametrize(
    "text", ["skip the plastic and glass kettles", "plastic aur glass wali kettle mat dikhao"]
)
def test_negation_reaches_every_listed_value(store, text):
    cat = Catalogue(store.data_dir)
    plan, _ = canonicalize(QueryPlan(sub_category="Electric Kettles"), text, cat, None)
    matches, _ = cat.search(plan)
    assert {r["product_id"] for r in matches} == {"K2"}


def test_feature_without_a_named_item_is_a_requirement(store):
    cat = Catalogue(store.data_dir)
    wants = Constraint(field="water_resistant", value=True, evidence="waterproof")
    search = QueryPlan(sub_category="Backpacks", constraints=[wants])
    plan, _ = canonicalize(search, "a waterproof backpack", cat, None)
    assert [c.field for c in plan.constraints] == ["water_resistant"]
    named = QueryPlan(sub_category="Backpacks", brand="Acme", constraints=[wants])
    plan, _ = canonicalize(named, "is the acme backpack waterproof?", cat, None)
    assert not plan.constraints
    assert "water_resistant" in plan.requested_fields


def test_product_request_beside_a_policy_phrase_reaches_the_parser(store):
    model = FakeModel([ModelError("parser reached")])
    app = ShoppingAssistant(store, model)
    _, trace = app.respond("Recommend a kettle and explain returns")
    assert not trace.get("parser_skipped_for_policy")
    assert model.calls


@pytest.mark.parametrize(
    ("text", "route"),
    [
        ("Recommend a kettle and explain returns", "both"),
        ("kettle tut gayi, return ho jayega?", "policy"),
    ],
)
def test_policy_phrase_with_a_product_keeps_only_a_real_search(store, text, route):
    from shopping.interpretation import Interpreter

    parsed = Extraction(sub_category="Electric Kettles", product_type="kettle")
    interpreter = Interpreter(Catalogue(store.data_dir), FakeModel([parsed]))
    plan = interpreter.extract(text, Conversation(), {})
    assert plan.route == route
