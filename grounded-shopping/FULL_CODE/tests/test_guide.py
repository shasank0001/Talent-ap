"""Shop-assistant behaviour: one useful question at a time, picks with reasons, alternatives."""

import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from test_engine import FakeModel

from api.main import create_app
from shopping.catalogue import Catalogue
from shopping.config import Settings
from shopping.dialogue import Dialogue
from shopping.engine import ShoppingAssistant
from shopping.guide import SearchState, ShoppingGuide
from shopping.presentation import ChatService
from shopping.responder import Responder
from shopping.schema import Constraint, Extraction, QueryPlan


def shirt(i, gender, sleeve, price, stock="in_stock", rating=4.0, reviews=20):
    return {
        "product_id": f"T{i:02d}",
        "title": f"Acme Line{i} {gender.title()} T-Shirt - Blue",
        "brand": "Acme",
        "category": "Apparel",
        "sub_category": "T-Shirts",
        "attributes": {"gender": gender, "sleeve": sleeve, "colour": "blue"},
        "price_inr": price,
        "mrp_inr": price + 200,
        "stock_status": stock,
        "rating": rating,
        "review_count": reviews,
    }


@pytest.fixture
def shirts(tmp_path):
    rows = [
        shirt(
            i,
            ["men", "women", "unisex"][i % 3],
            ["half sleeve", "full sleeve"][i % 2],
            200 + 50 * i,
        )
        for i in range(12)
    ]
    rows[0]["stock_status"] = "out_of_stock"
    rows[5]["rating"], rows[5]["review_count"] = 4.9, 300
    (tmp_path / "catalogue.jsonl").write_text("\n".join(map(json.dumps, rows)))
    (tmp_path / "policy.md").write_text("## 1. Returns\n### 1.1 Return window\n30 days.\n")
    return replace(Settings(), data_dir=tmp_path)


def all_rows(settings):
    cat = Catalogue(settings.data_dir)
    return cat, ShoppingGuide(cat), cat.rows


def test_first_question_is_who_it_is_for_with_real_counts(shirts):
    _, guide, rows = all_rows(shirts)
    question = guide.question(rows, QueryPlan(sub_category="T-Shirts"), SearchState())
    assert question.field == "gender"
    assert {o["label"] for o in question.options[:3]} == {"Men · 4", "Women · 4", "Unisex · 4"}
    assert question.options[-1]["label"] == "Doesn't matter"


def test_known_requirements_are_not_asked_again_and_budget_comes_next(shirts):
    _, guide, rows = all_rows(shirts)
    plan = QueryPlan(sub_category="T-Shirts", constraints=[Constraint(field="gender", value="men")])
    question = guide.question(rows, plan, SearchState())
    assert question.field == "price_inr"
    assert all(o["adjust"]["op"] == "lte" for o in question.options[:-1])


@pytest.mark.parametrize(
    "state", [SearchState(quiet=True), SearchState(questions=2)], ids=["show-all", "two-asked"]
)
def test_it_stops_asking_when_told_or_after_two_questions(shirts, state):
    _, guide, rows = all_rows(shirts)
    assert guide.question(rows, QueryPlan(sub_category="T-Shirts"), state) is None


def test_it_stops_asking_when_few_results_remain(shirts):
    _, guide, rows = all_rows(shirts)
    assert guide.question(rows[:8], QueryPlan(sub_category="T-Shirts"), SearchState()) is None


def test_picks_have_reasons_and_out_of_stock_goes_last(shirts):
    _, guide, rows = all_rows(shirts)
    shown, reasons = guide.curate(rows)
    assert reasons["T05"] == "best rated"
    assert reasons["T01"] == "lowest price"  # T00 is cheaper but cannot be ordered
    assert shown[0]["product_id"] == "T05"
    assert "T00" not in [r["product_id"] for r in shown]


def test_no_match_offers_the_closest_relaxation(shirts):
    _, guide, _ = all_rows(shirts)
    plan = QueryPlan(
        sub_category="T-Shirts",
        constraints=[
            Constraint(field="gender", value="men"),
            Constraint(field="price_inr", op="lt", value=100),
        ],
    )
    options = guide.alternatives(plan)
    assert options[0]["adjust"] == {"kind": "relax", "field": "price_inr"}
    assert options[0]["count"] == 4


def test_recipient_words_map_to_gender(shirts):
    _, guide, _ = all_rows(shirts)
    assert guide.recipient("papa ke liye tshirt") == "men"
    assert guide.recipient("gift for my sister") == "women"
    assert guide.recipient("tshirt dikhao") == ""


def chat(settings, replies):
    model = FakeModel(replies)
    assistant = ShoppingAssistant(settings, model)
    service = ChatService(
        assistant, Responder(assistant.catalogue, model), Dialogue(model, assistant.catalogue)
    )
    return TestClient(create_app(service, settings))


def turn(client, message, **extra):
    body = {"conversation_id": "guide-convo-1", "message": message, "natural": False, **extra}
    return client.post("/api/chat", json=body).json()


def test_tapping_an_option_narrows_exactly_and_asks_the_next_question(shirts):
    client = chat(shirts, [Extraction(intent="browse", sub_category="T-Shirts")])
    first = turn(client, "tshirts dikhao")
    assert first["total_matches"] == 12
    men = next(o for o in first["options"] if o["label"].startswith("Men"))
    second = turn(client, "Men", adjust=men["adjust"])
    assert second["total_matches"] == 4
    assert "gender eq men" in second["understood"]["constraints"]
    assert second["options"] == []  # four left: enough to just show


def test_for_my_father_selects_mens_without_asking(shirts):
    client = chat(shirts, [Extraction(intent="browse", sub_category="T-Shirts")])
    reply = turn(client, "papa ke liye tshirt dikhao")
    assert reply["total_matches"] == 4
    assert all(p["title"].split()[2] == "Men" for p in reply["products"])


def test_doesnt_matter_keeps_the_search_and_stops_asking(shirts):
    client = chat(shirts, [Extraction(intent="browse", sub_category="T-Shirts")])
    first = turn(client, "tshirts dikhao")
    skip = first["options"][-1]
    second = turn(client, skip["message"], adjust=skip["adjust"])
    assert second["total_matches"] == 12
    assert second["options"] == []


def test_fallback_wording_is_plain_and_in_the_shoppers_language():
    from shopping.guide import Question, plain_reply

    budget = Question("price_inr", "what budget they have in mind", [])
    assert plain_reply(20, budget, True) == (
        "20 options mil gaye — kuch acche picks neeche hain. Budget kitna rakhein?"
    )
    assert plain_reply(4, None, False) == "4 options match — a few good picks are below."
