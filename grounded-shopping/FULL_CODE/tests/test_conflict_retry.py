"""Phrase rules send a plan back only when they would change what it finds, and an unresolved
retry answers as V2.3 would have."""

from dataclasses import replace

from test_engine import FakeModel

from shopping.engine import ShoppingAssistant
from shopping.schema import Constraint, Conversation, Extraction, QueryPlan


def price_plan(op, requested=()):
    return Extraction(
        sub_category="Running Shoes",
        intent="browse",
        constraints=[Constraint(field="price_inr", op=op, value=500, evidence="500 se zyada")],
        requested_fields=list(requested),
    )


def app_with(settings, replies, fallback="rewrite"):
    class RecordingModel(FakeModel):
        def structured(self, system, user, schema):
            self.payloads = [*getattr(self, "payloads", []), user]
            return super().structured(system, user, schema)

    model = RecordingModel(replies)
    mode = replace(settings, normalization_mode="conflict_retry", conflict_fallback=fallback)
    return ShoppingAssistant(mode, model), model


def test_conflict_is_returned_to_model_once_and_corrected_plan_is_used(settings):
    app, model = app_with(settings, [price_plan("lt"), price_plan("gte")])
    _, trace = app.respond("running shoes 500 se zyada dikhao")
    assert [a["status"] for a in trace["interpretation_attempts"]] == ["conflict", "valid"]
    assert model.payloads[1]["rejected_extraction"]["constraints"][0]["op"] == "lt"
    conflict = model.payloads[1]["normalization_conflicts"][0]
    assert conflict["slot"] == "search"
    assert (conflict["model_matches"], conflict["phrase_check_matches"]) == (0, 3)
    assert trace["effective_plan"]["constraints"][0]["op"] == "gte"


def test_unresolved_conflict_answers_with_the_v23_rewrite(settings):
    app, model = app_with(settings, [price_plan("lt"), price_plan("lt")])
    prior = QueryPlan(sub_category="Running Shoes", intent="browse")
    app.conversations["test"] = Conversation(plan=prior.model_copy(deep=True))
    result, trace = app.respond("running shoes 500 se zyada dikhao", "test")
    assert len(model.calls) == 2
    assert trace["conflict_resolution"] == "v2_3_rewrite_after_unresolved_conflict"
    assert trace["effective_plan"]["constraints"][0]["op"] == "gte"
    assert result["action"] != "clarify" or result["cited_product_ids"]


def test_model_fallback_keeps_a_plan_the_model_repeats(settings):
    app, _ = app_with(settings, [price_plan("lt"), price_plan("lt")], fallback="model")
    _, trace = app.respond("running shoes 500 se zyada dikhao")
    assert trace["conflict_resolution"] == "model_repeated_its_plan"
    assert trace["effective_plan"]["constraints"][0]["op"] == "lt"


def test_model_fallback_uses_rewrite_when_the_retry_changes_its_answer(settings):
    # "lt 500" finds nothing; "lte 500" finds one shoe, so the model changed its search.
    app, _ = app_with(settings, [price_plan("lt"), price_plan("lte")], fallback="model")
    _, trace = app.respond("running shoes 500 se zyada dikhao")
    assert trace["conflict_resolution"] == "v2_3_rewrite_after_unresolved_conflict"


def test_requested_fields_and_equivalent_filters_are_not_conflicts(settings):
    app, _ = app_with(settings, [])
    interpreter, state = app.interpreter, Conversation()
    base = dict(sub_category="Running Shoes", intent="browse")
    model = QueryPlan(
        **base,
        requested_fields=["material"],
        constraints=[Constraint(field="colour", value="blue", evidence="blue")],
    )
    checked = QueryPlan(
        **base,
        requested_fields=["price_inr"],
        constraints=[Constraint(field="colour", op="in", value=["blue"], evidence="blue shoes")],
    )
    assert interpreter.material_conflicts(model, checked, state) == []


def test_ranking_and_refusal_differences_are_conflicts(settings):
    app, _ = app_with(settings, [])
    interpreter, state = app.interpreter, Conversation()
    plan = QueryPlan(sub_category="Running Shoes", intent="browse")
    ranked = plan.model_copy(update={"intent": "cheapest"})
    refused = plan.model_copy(update={"unsupported_product": True})
    slots = lambda a, b: [c["slot"] for c in interpreter.material_conflicts(a, b, state)]  # noqa: E731
    assert slots(plan, ranked) == ["intent"]
    assert slots(plan, refused) == ["unsupported_product"]


def test_follow_up_matches_are_compared_after_merging_the_active_search(settings):
    app, _ = app_with(settings, [])
    state = Conversation(
        plan=QueryPlan(
            sub_category="Running Shoes",
            constraints=[Constraint(field="colour", value="blue", evidence="blue")],
        )
    )
    delta = dict(operation="refine_search", follow_up=True)
    cheap = QueryPlan(**delta, constraints=[Constraint(field="price_inr", op="lte", value=900)])
    cheaper = QueryPlan(**delta, constraints=[Constraint(field="price_inr", op="lte", value=550)])
    # Only the blue 500 shoe remains under either bound, so the two follow-ups agree.
    assert app.interpreter.material_conflicts(cheap, cheaper, state) == []


def test_legacy_mode_still_applies_v23_rewrite(settings):
    model = FakeModel([price_plan("lt")])
    app = ShoppingAssistant(replace(settings, normalization_mode="rewrite"), model)
    _, trace = app.respond("running shoes 500 se zyada dikhao")
    assert len(model.calls) == 1
    assert trace["effective_plan"]["constraints"][0]["op"] == "gte"
