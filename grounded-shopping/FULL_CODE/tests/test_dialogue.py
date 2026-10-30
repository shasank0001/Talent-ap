"""The web chat asks back instead of refusing when it cannot tell what the shopper wants."""

from fastapi.testclient import TestClient
from test_engine import FakeModel

from api.main import create_app
from shopping.dialogue import Dialogue, DialogueAct, price_chips, unanchored_refusal
from shopping.engine import ShoppingAssistant
from shopping.presentation import ChatService
from shopping.responder import Responder
from shopping.schema import Extraction, Mention


def client_for(settings, replies):
    model = FakeModel(replies)
    assistant = ShoppingAssistant(settings, model)
    dialogue = Dialogue(model, assistant.catalogue)
    service = ChatService(assistant, Responder(assistant.catalogue, model), dialogue)
    return TestClient(create_app(service, settings)), service


def say(client, message, conversation="dialogue-convo-1", **extra):
    body = {"conversation_id": conversation, "message": message, "natural": False, **extra}
    return client.post("/api/chat", json=body).json()


def test_greeting_gets_a_greeting_not_a_refusal(settings):
    client, service = client_for(settings, [Extraction(), DialogueAct(kind="greeting")])
    reply = say(client, "hello kaise ho")
    assert reply["action"] == "answer"
    assert reply["text"].startswith("Namaste")
    assert reply["options"]  # category suggestions to start from
    assert "dialogue-convo-1" not in service.awaiting


def test_missing_product_type_is_asked_and_the_answer_completes_the_request(settings):
    ask = DialogueAct(kind="shopping", categories=["Lip Balm"])
    answer = Extraction(
        intent="browse",
        sub_category="Lip Balm",
        product_line=Mention(text="PearlGo", evidence="PearlGo"),
    )
    client, service = client_for(settings, [Extraction(), ask, answer])
    first = say(client, "something under 150 please")
    assert first["action"] == "clarify"
    assert first["options"][0]["label"] == "Lip Balm"
    assert service.awaiting["dialogue-convo-1"] == "something under 150 please"
    second = say(client, "PearlGo lip balm")
    assert second["carried_request"] == "something under 150 please PearlGo lip balm"
    assert [p["id"] for p in second["products"]] == ["D"]  # the ₹100 one; ₹180 is over budget


def test_named_unsold_item_still_refuses_without_asking(settings):
    client, _ = client_for(settings, [Extraction(not_sold_class="phones")])
    reply = say(client, "redmi note 13 price")
    assert reply["action"] == "refuse"
    assert reply["reason"] != "follow_up_question"


def test_policy_answer_from_the_classifier_keeps_the_refusal():
    trace = {"reason": "policy_gap", "parser_skipped_for_policy": False}
    assert unanchored_refusal(trace)
    assert not unanchored_refusal({"reason": "policy_gap", "parser_skipped_for_policy": True})


def test_price_chips_split_the_real_matches_at_round_amounts():
    chips = price_chips([199, 249, 299, 349, 399, 449, 799, 999, 1299])
    assert [c["message"] for c in chips] == ["under 300", "under 500"]
    assert price_chips([199, 249]) == []


def test_suggestions_are_unique_and_varied(settings):
    model = FakeModel([])
    dialogue = Dialogue(model, ShoppingAssistant(settings, model).catalogue)
    picks = dialogue.suggestions(["Lip Balm", "Lip Balm", "Running Shoes", "Lip Balm"])
    assert picks == ["Lip Balm", "Running Shoes"]
