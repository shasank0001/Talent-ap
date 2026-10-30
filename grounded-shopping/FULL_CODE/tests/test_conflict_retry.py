"""The experimental phrase checker reports disagreements without editing the model plan."""

from dataclasses import replace

import pytest
from test_engine import FakeModel

from shopping.catalogue import Catalogue
from shopping.engine import ShoppingAssistant
from shopping.normalization import NormalizationConflict, canonicalize
from shopping.schema import Constraint, Conversation, Extraction, QueryPlan


def price_plan(op):
    return Extraction(
        sub_category="Running Shoes",
        intent="browse",
        constraints=[Constraint(field="price_inr", op=op, value=500, evidence="500 se zyada")],
    )


def test_conflict_is_returned_to_model_once_and_corrected_plan_is_used(settings):
    class RecordingModel(FakeModel):
        def structured(self, system, user, schema):
            self.payloads = [*getattr(self, "payloads", []), user]
            return super().structured(system, user, schema)

    model = RecordingModel([price_plan("lt"), price_plan("gte")])
    app = ShoppingAssistant(replace(settings, normalization_mode="conflict_retry"), model)
    _, trace = app.respond("running shoes 500 se zyada dikhao")
    assert [a["status"] for a in trace["interpretation_attempts"]] == ["invalid", "valid"]
    assert model.payloads[1]["rejected_extraction"]["constraints"][0]["op"] == "lt"
    assert model.payloads[1]["normalization_conflicts"][0]["slot"] == "constraints"
    assert trace["effective_plan"]["constraints"][0]["op"] == "gte"
    assert trace["normalization_repairs"] == []


def test_second_conflict_clarifies_without_mutating_active_search(settings):
    model = FakeModel([price_plan("lt"), price_plan("lt")])
    app = ShoppingAssistant(replace(settings, normalization_mode="conflict_retry"), model)
    prior = QueryPlan(sub_category="Running Shoes", intent="browse")
    app.conversations["test"] = Conversation(plan=prior.model_copy(deep=True))
    result, trace = app.respond("running shoes 500 se zyada dikhao", "test")
    assert result["action"] == "clarify"
    assert trace["reason"] == "interpretation_uncertain"
    assert len(model.calls) == 2
    assert app.conversations["test"].plan == prior
    assert "effective_plan" not in trace


def test_read_only_check_does_not_change_input_even_on_disagreement(settings):
    plan = QueryPlan(
        sub_category="Running Shoes",
        intent="browse",
        constraints=[Constraint(field="price_inr", op="lt", value=500, evidence="500")],
    )
    before = plan.model_dump()
    with pytest.raises(NormalizationConflict):
        canonicalize(
            plan, "running shoes 500 se zyada", Catalogue(settings.data_dir), None, report_only=True
        )
    assert plan.model_dump() == before


def test_evidence_and_order_only_changes_are_not_semantic_conflicts(settings):
    plan = QueryPlan(
        sub_category="Running Shoes",
        intent="browse",
        constraints=[Constraint(field="colour", value="blue", evidence="blue running shoes")],
    )
    checked, notes = canonicalize(
        plan, "show blue running shoes", Catalogue(settings.data_dir), None, report_only=True
    )
    assert checked == plan
    assert notes == []


def test_legacy_mode_still_applies_v23_rewrite(settings):
    model = FakeModel([price_plan("lt")])
    app = ShoppingAssistant(replace(settings, normalization_mode="rewrite"), model)
    _, trace = app.respond("running shoes 500 se zyada dikhao")
    assert len(model.calls) == 1
    assert trace["effective_plan"]["constraints"][0]["op"] == "gte"


def test_catalogue_identity_spacing_is_representation_not_conflict(settings):
    plan = QueryPlan(
        sub_category="Running Shoes",
        intent="lookup",
        brand="Acme",
        product_line="Cloud Go",
    )
    checked, _ = canonicalize(
        plan,
        "Acme Cloud Go running shoes price",
        Catalogue(settings.data_dir),
        None,
        report_only=True,
    )
    assert checked.product_line == "Cloud Go"
    assert checked == plan
