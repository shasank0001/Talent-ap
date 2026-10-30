"""V2 tests exercise extraction, evidence, and state transitions through the app."""

import json
from dataclasses import replace

import pytest
from test_engine import FakeModel

from shopping.catalogue import Catalogue
from shopping.config import Settings
from shopping.context import ContextBuilder
from shopping.engine import ShoppingAssistant
from shopping.interpretation import InterpretationError, Interpreter
from shopping.schema import Constraint, Conversation, Extraction, FieldRequest, Mention, QueryPlan


def test_context_uses_category_fields_and_preserves_unknown_branch(settings):
    builder = ContextBuilder(Catalogue(settings.data_dir))
    context = builder.build("blue running shoes", Conversation())
    assert "material" in context["fields"]
    assert "pack_of" not in context["fields"]
    assert context["fields"]["water_resistant"]["type"] == "boolean"
    schema = builder.schema(context).model_json_schema()
    assert "unknown" in str(schema)
    assert "catalogue" not in context.get("prices", {})


def test_category_value_is_relocated_without_dropping_requirement(settings):
    cat = Catalogue(settings.data_dir)
    interpreter = Interpreter(cat, FakeModel())
    state = Conversation()
    context = interpreter.context.build("cotton running shoes", state)
    delta, notes = interpreter.validate(
        Extraction(
            sub_category="Running Shoes",
            constraints=[Constraint(field="colour", value="cotton", evidence="cotton")],
        ),
        "cotton running shoes",
        state,
        context,
    )
    assert {c.field: c.value for c in delta.constraints} == {"material": "cotton"}
    assert any("relocated" in n for n in notes)


def test_real_unknown_colour_is_not_silently_relaxed(settings):
    app = ShoppingAssistant(
        settings,
        FakeModel(
            [
                Extraction(
                    intent="browse",
                    sub_category="Running Shoes",
                    constraints=[Constraint(field="colour", value="burgundy", evidence="burgundy")],
                )
            ]
        ),
    )
    answer, trace = app.respond("burgundy running shoes dikhao")
    assert answer["action"] == "refuse"
    assert any(c["value"] == "burgundy" for c in trace["effective_plan"]["constraints"])


def test_invented_filter_is_dropped_without_a_repair_call(settings):
    invented = Extraction(
        intent="browse",
        sub_category="Running Shoes",
        constraints=[Constraint(field="colour", value="blue", evidence="running shoes")],
    )
    model = FakeModel([invented])
    answer, trace = ShoppingAssistant(settings, model).respond("show running shoes")
    assert answer["action"] == "answer"
    assert len(model.calls) == 1
    assert not [c for c in trace["effective_plan"]["constraints"] if c["field"] == "colour"]


def test_misplaced_field_gets_one_bounded_repair(settings):
    invalid = Extraction(
        intent="browse",
        sub_category="Running Shoes",
        constraints=[Constraint(field="capacity_l", value=1.5, evidence="running shoes")],
    )
    corrected = Extraction(intent="browse", sub_category="Running Shoes")
    model = FakeModel([invalid, corrected])
    answer, trace = ShoppingAssistant(settings, model).respond("show running shoes")
    assert answer["action"] == "answer"
    assert [a["status"] for a in trace["interpretation_attempts"]] == ["invalid", "valid"]


def test_unrepaired_interpretation_does_not_claim_catalogue_absence(settings):
    invalid = Extraction(
        sub_category="Running Shoes",
        constraints=[Constraint(field="capacity_l", value=1.5, evidence="running shoes")],
    )
    model = FakeModel([invalid, invalid])
    answer, trace = ShoppingAssistant(settings, model).respond("show running shoes")
    assert answer["action"] == "clarify"
    assert trace["reason"] == "interpretation_uncertain"
    assert "couldn't find" not in answer["answer_text"]
    assert len(model.calls) == 2


def test_explicit_unknown_fact_is_not_forced_into_supported_field(settings):
    model = FakeModel(
        [
            Extraction(
                sub_category="Running Shoes",
                product_line=Mention(text="GlideFit", evidence="GlideFit"),
                requested_fields=[FieldRequest(field="unknown", evidence="made in India")],
            )
        ]
    )
    answer, trace = ShoppingAssistant(settings, model).respond(
        "GlideFit running shoes made in India?"
    )
    assert answer["action"] == "refuse"
    assert trace["reason"] == "requested_field_unknown"
    assert answer["stated_prices"] == []


def test_clarification_search_is_restricted_to_pending_ids(settings):
    model = FakeModel(
        [
            Extraction(
                operation="resolve_variant",
                constraints=[Constraint(field="colour", value="green", evidence="green")],
            )
        ]
    )
    app = ShoppingAssistant(settings, model)
    app.conversations["test"] = Conversation(
        plan=QueryPlan(sub_category="Running Shoes", requested_fields=["price_inr"]),
        pending_ids=["A", "C"],
    )
    answer, trace = app.respond("green wali", "test")
    assert answer["action"] == "clarify"
    assert set(answer["cited_product_ids"]) == {"A", "C"}
    assert "B" not in answer["cited_product_ids"]
    assert trace["reason"] == "pending_variant_not_resolved"


def test_new_topic_does_not_copy_old_model_slots(settings):
    model = FakeModel(
        [
            Extraction(
                operation="refine_search",
                intent="browse",
                sub_category="Lip Balm",
                brand=Mention(text="Nike", evidence="Nike"),
                product_line=Mention(text="AirPhone", evidence="AirPhone"),
            )
        ]
    )
    app = ShoppingAssistant(settings, model)
    app.conversations["test"] = Conversation(
        plan=QueryPlan(
            sub_category="Running Shoes",
            brand="Nike",
            product_line="AirPhone",
            unsupported_product=True,
        )
    )
    answer, trace = app.respond("lip balm dikhao", "test")
    assert answer["action"] == "answer"
    assert trace["effective_plan"]["brand"] == ""
    assert trace["effective_plan"]["operation"] == "new_search"


@pytest.fixture
def kettles(tmp_path):
    rows = []
    for pid, capacity, price in [("K1", 1.5, 600), ("K2", 1.2, 300)]:
        rows.append(
            {
                "product_id": pid,
                "title": f"Acme CloudGo Glass Kettle {capacity} L",
                "brand": "Acme",
                "sub_category": "Electric Kettles",
                "category": "Small Appliances",
                "attributes": {"capacity_l": capacity, "material": "glass", "auto_shutoff": True},
                "price_inr": price,
                "mrp_inr": price + 100,
                "stock_status": "in_stock",
                "rating": None,
                "review_count": 0,
            }
        )
    (tmp_path / "catalogue.jsonl").write_text("\n".join(map(json.dumps, rows)))
    (tmp_path / "policy.md").write_text("## 1. Returns\n### 1.1 Return window\n30 days.\n")
    return replace(Settings(), data_dir=tmp_path)


def test_inherited_capacity_survives_old_evidence_and_wrong_operation(kettles):
    model = FakeModel(
        [
            Extraction(
                sub_category="Electric Kettles",
                intent="browse",
                constraints=[Constraint(field="capacity_l", value=1.5, evidence="1.5 litre")],
            ),
            Extraction(
                operation="refine_search",
                intent="browse",
                constraints=[Constraint(field="material", value="glass", evidence="glass")],
            ),
            Extraction(
                operation="new_search",
                intent="cheapest",
                constraints=[
                    Constraint(field="capacity_l", value=1.5, evidence="1.5 litre"),
                    Constraint(field="material", value="glass", evidence="glass"),
                ],
            ),
        ]
    )
    app = ShoppingAssistant(kettles, model)
    app.respond("1.5 litre kettle chahiye")
    app.respond("glass wali")
    answer, trace = app.respond("inme sabse sasti?")
    assert answer["stated_prices"] == [{"product_id": "K1", "price_inr": 600}]
    assert {c["field"]: c["value"] for c in trace["effective_plan"]["constraints"]} == {
        "capacity_l": 1.5,
        "material": "glass",
    }


def test_explicit_remove_budget_retains_other_requirements(kettles):
    model = FakeModel(
        [
            Extraction(
                operation="refine_search",
                intent="browse",
                remove_constraints=[FieldRequest(field="price_inr", evidence="remove budget")],
            )
        ]
    )
    app = ShoppingAssistant(kettles, model)
    app.conversations["test"] = Conversation(
        plan=QueryPlan(
            sub_category="Electric Kettles",
            constraints=[
                Constraint(field="material", value="glass"),
                Constraint(field="price_inr", op="lt", value=500),
            ],
        )
    )
    answer, trace = app.respond("remove budget", "test")
    assert answer["action"] == "answer"
    assert {c["field"] for c in trace["effective_plan"]["constraints"]} == {"material"}


def test_removal_requires_an_explicit_instruction(settings):
    interpreter = Interpreter(Catalogue(settings.data_dir), FakeModel())
    state = Conversation(plan=QueryPlan(sub_category="Running Shoes"))
    question = "blue shoes"
    with pytest.raises(InterpretationError, match="Removing a constraint"):
        interpreter.validate(
            Extraction(
                operation="refine_search",
                remove_constraints=[FieldRequest(field="price_inr", evidence="blue shoes")],
            ),
            question,
            state,
            interpreter.context.build(question, state),
        )


def test_description_is_not_accepted_as_a_brand(kettles):
    interpreter = Interpreter(Catalogue(kettles.data_dir), FakeModel())
    state = Conversation()
    question = "1.5 litre kettle dikhao"
    bad = Extraction(
        sub_category="Electric Kettles",
        brand=Mention(text="1.5 litre kettle", evidence="1.5 litre kettle"),
    )
    delta, notes = interpreter.validate(
        bad, question, state, interpreter.context.build(question, state)
    )
    assert delta.brand == ""
    assert "description_is_not_an_identity:brand" in notes
    assert any(c.field == "capacity_l" and c.value == 1.5 for c in delta.constraints)


def test_repeated_measurement_is_not_revalidated_against_new_budget(kettles):
    interpreter = Interpreter(Catalogue(kettles.data_dir), FakeModel())
    state = Conversation(
        plan=QueryPlan(
            sub_category="Electric Kettles",
            constraints=[Constraint(field="capacity_l", value=1.5, evidence="1.5 litre")],
        )
    )
    question = "under 700 wale"
    delta, _ = interpreter.validate(
        Extraction(
            operation="refine_search",
            constraints=[
                Constraint(field="capacity_l", value=1.5, evidence="700"),
                Constraint(field="price_inr", op="lt", value=700, evidence="under 700"),
            ],
        ),
        question,
        state,
        interpreter.context.build(question, state),
    )
    plan = state.update(delta)
    assert {c.field: c.value for c in plan.constraints} == {"capacity_l": 1.5, "price_inr": 700}


def test_small_spelling_normalization_keeps_actual_source_text(settings):
    interpreter = Interpreter(Catalogue(settings.data_dir), FakeModel())
    state = Conversation()
    question = "acm CloudGo price"
    delta, _ = interpreter.validate(
        Extraction(brand=Mention(text="Acme", evidence="acm CloudGo")),
        question,
        state,
        interpreter.context.build(question, state),
    )
    assert delta.brand == "acm"


def test_budget_phrase_cannot_be_reinterpreted_as_old_measurement(kettles):
    interpreter = Interpreter(Catalogue(kettles.data_dir), FakeModel())
    state = Conversation(
        plan=QueryPlan(
            sub_category="Electric Kettles",
            constraints=[Constraint(field="capacity_l", value=1.5, evidence="1.5 litre")],
        )
    )
    question = "glass wali 800 ke andar"
    delta, _ = interpreter.validate(
        Extraction(
            operation="refine_search",
            intent="browse",
            constraints=[
                Constraint(field="capacity_l", op="lt", value=1.5, evidence="800 ke andar")
            ],
        ),
        question,
        state,
        interpreter.context.build(question, state),
    )
    plan = state.update(delta)
    assert {c.field: c.value for c in plan.constraints} == {
        "capacity_l": 1.5,
        "material": "glass",
        "price_inr": 800,
    }


def test_boolean_filter_cannot_be_invented_from_an_unrelated_phrase(settings):
    interpreter = Interpreter(Catalogue(settings.data_dir), FakeModel())
    state = Conversation()
    question = "blue running shoes"
    bad = Extraction(
        sub_category="Running Shoes",
        constraints=[Constraint(field="water_resistant", value=True, evidence="blue")],
    )
    plan, notes = interpreter.validate(
        bad, question, state, interpreter.context.build(question, state)
    )
    assert not [c for c in plan.constraints if c.field == "water_resistant"]
    assert "dropped_unnamed_feature:water_resistant" in notes


def test_unsupported_type_is_not_made_supported_by_a_model_category(settings):
    model = FakeModel(
        [Extraction(intent="browse", sub_category="Running Shoes", product_type="smartwatch")]
    )
    answer, trace = ShoppingAssistant(settings, model).respond("smartwatch under 3000")
    assert answer["action"] == "refuse"
    assert trace["effective_plan"]["unsupported_product"]
    assert answer["cited_product_ids"] == []


def test_replacement_does_not_require_a_separate_removal_phrase(kettles):
    interpreter = Interpreter(Catalogue(kettles.data_dir), FakeModel())
    state = Conversation(
        plan=QueryPlan(
            sub_category="Electric Kettles", constraints=[Constraint(field="capacity_l", value=1.5)]
        )
    )
    question = "1.2 litre wala"
    delta, _ = interpreter.validate(
        Extraction(
            operation="refine_search",
            constraints=[Constraint(field="capacity_l", value=1.2, evidence="1.2 litre")],
            remove_constraints=[FieldRequest(field="capacity_l", evidence="1.2 litre")],
        ),
        question,
        state,
        interpreter.context.build(question, state),
    )
    assert {c.field: c.value for c in state.update(delta).constraints} == {"capacity_l": 1.2}


def test_pure_ranking_uses_active_search_without_new_model_slots(kettles):
    model = FakeModel()
    app = ShoppingAssistant(kettles, model)
    app.conversations["test"] = Conversation(
        plan=QueryPlan(
            sub_category="Electric Kettles",
            constraints=[
                Constraint(field="capacity_l", value=1.5),
                Constraint(field="material", value="glass"),
            ],
        )
    )
    answer, trace = app.respond("Among these, which is cheapest?", "test")
    assert answer["stated_prices"] == [{"product_id": "K1", "price_inr": 600}]
    assert model.calls == []
    assert trace["effective_plan"]["operation"] == "refine_search"


def test_conservative_name_spelling_aliases_keep_unknown_brands_unknown(settings):
    assert Catalogue.resolve("ghumo", ["Ghoomo"]) == ["Ghoomo"]
    assert Catalogue.resolve("sonic", ["Sonique"]) == ["Sonique"]
    assert Catalogue.resolve("Nike", ["Acme", "Ghoomo", "Sonique"]) == []


def test_hinglish_refund_followup_uses_policy_context(settings):
    path = settings.data_dir / "policy.md"
    path.write_text(
        path.read_text() + "\n## 1. Returns\n### 1.5 Refunds\nRefunds take 5–7 business days.\n"
    )
    from shopping.schema import PolicySelection

    model = FakeModel([PolicySelection(sections=["1.5"])])
    answer, trace = ShoppingAssistant(settings, model).respond("paise kab tak wapas aayenge")
    assert answer["action"] == "answer"
    assert answer["cited_policy_sections"] == ["1.5"]
    assert trace["parser_skipped_for_policy"]


def test_field_only_reply_cannot_reset_material_even_with_new_search_flag(settings):
    model = FakeModel(
        [
            Extraction(
                operation="new_search",
                intent="browse",
                constraints=[Constraint(field="colour", value="green", evidence="green")],
            )
        ]
    )
    app = ShoppingAssistant(settings, model)
    app.conversations["test"] = Conversation(
        plan=QueryPlan(
            sub_category="Running Shoes",
            constraints=[Constraint(field="material", value="cotton blend")],
        )
    )
    answer, trace = app.respond("Only green", "test")
    assert answer["action"] == "answer"
    assert answer["cited_product_ids"] == ["B"]
    assert trace["effective_plan"]["operation"] == "refine_search"
    assert {c["field"]: c["value"] for c in trace["effective_plan"]["constraints"]} == {
        "material": "cotton blend",
        "colour": "green",
    }


def test_single_value_membership_is_typed_correctly(settings):
    model = FakeModel(
        [
            Extraction(
                intent="browse",
                sub_category="Running Shoes",
                constraints=[Constraint(field="colour", op="in", value="green", evidence="green")],
            )
        ]
    )
    answer, trace = ShoppingAssistant(settings, model).respond("green running shoes dikhao")
    assert answer["cited_product_ids"] == ["B"]
    assert trace["effective_plan"]["constraints"][0]["op"] == "eq"


def test_requested_unknown_fact_is_not_replaced_by_a_product_descriptor(kettles):
    model = FakeModel(
        [
            Extraction(
                sub_category="Electric Kettles",
                product_line=Mention(text="CloudGo", evidence="CloudGo"),
                requested_fields=[FieldRequest(field="capacity_l", evidence="1.5 L")],
            )
        ]
    )
    answer, trace = ShoppingAssistant(kettles, model).respond(
        "What is the country of manufacture for Acme CloudGo glass kettle 1.5 L?"
    )
    assert answer["action"] == "refuse"
    assert "country_of_origin" in trace["effective_plan"]["requested_fields"]


def test_list_membership_checks_values_not_the_serialized_list():
    row = {"attributes": {"sizes": ["S", "M"]}}
    assert Catalogue.matches(row, Constraint(field="sizes", op="in", value=["M", "L"]))
    assert not Catalogue.matches(row, Constraint(field="sizes", op="in", value=["XL"]))


def test_availability_question_never_filters_away_out_of_stock_variants(settings):
    model = FakeModel(
        [
            Extraction(
                sub_category="Running Shoes",
                product_line=Mention(text="CloudGo", evidence="CloudGo"),
                constraints=[
                    Constraint(
                        field="stock_status", op="in", value="available", evidence="stock me hai?"
                    )
                ],
                requested_fields=[FieldRequest(field="stock_status", evidence="stock me hai?")],
            )
        ]
    )
    answer, trace = ShoppingAssistant(settings, model).respond(
        "CloudGo running shoes stock me hai?"
    )
    assert answer["action"] == "clarify"
    assert set(answer["cited_product_ids"]) == {"A", "B"}
    assert not any(c["field"] == "stock_status" for c in trace["effective_plan"]["constraints"])
