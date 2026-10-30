"""The natural reply may reword verified facts but can never add one."""

import pytest
from fastapi.testclient import TestClient
from test_engine import FakeModel

from api.main import create_app
from shopping.catalogue import Catalogue
from shopping.engine import ShoppingAssistant
from shopping.llm import ModelError
from shopping.presentation import ChatService, clarify_options
from shopping.responder import Reply, ReplyFacts, ReplyRejected, Responder, natural_or_template
from shopping.schema import Extraction, Mention


def facts(settings, action="answer", ids=("A",), policy=None, question="cloudgo shoes price?"):
    cat = Catalogue(settings.data_dir)
    rows = [cat.by_id[i] for i in ids]
    return cat, ReplyFacts(question, action, rows, policy or {}, len(rows), [])


def write(settings, text, **kwargs):
    cat, reply_facts = facts(settings, **kwargs)
    return Responder(cat, FakeModel([Reply(reply=text)])).write(reply_facts)


def test_placeholders_are_filled_from_the_catalogue(settings):
    text = write(settings, "{P1} is {P1.price} and {P1.stock}.")
    assert text == "Acme CloudGo Running Shoes - Blue is ₹500 and out of stock."


@pytest.mark.parametrize(
    "draft",
    [
        "{P1} costs ₹450.",  # typed price
        "{P1} is 20% off.",  # invented number
        "Try SKU-ZZZ instead.",  # product ID in prose
        "{P3} is cheaper.",  # no such product
        "{P1.weight_g} grams.",  # field the product does not have
        "",
    ],
)
def test_unsupported_wording_is_rejected(settings, draft):
    with pytest.raises(ReplyRejected):
        write(settings, draft)


def test_numbers_from_the_question_or_policy_are_allowed(settings):
    policy = {"2.1": "Free on orders of ₹499 or more."}
    text = write(settings, "Orders of ₹499 or more ship free.", ids=(), policy=policy)
    assert "499" in text


def test_clarification_must_ask_a_question(settings):
    with pytest.raises(ReplyRejected):
        write(settings, "Two lip balms match.", action="clarify", ids=("D", "E"))


def test_uncited_catalogue_brand_is_rejected(tmp_path, settings):
    cat, reply_facts = facts(settings)
    responder = Responder(cat, FakeModel([Reply(reply="Also see Zentrix.")]))
    responder.brands.add("zentrix")
    with pytest.raises(ReplyRejected):
        responder.write(reply_facts)


def test_model_failure_falls_back_to_the_exact_template(settings):
    cat, reply_facts = facts(settings)
    responder = Responder(cat, FakeModel([ModelError("down")]))
    text, source, note = natural_or_template(responder, reply_facts, "TEMPLATE")
    assert (text, source) == ("TEMPLATE", "template_fallback")
    assert note == "ModelError: down"


def test_clarify_options_name_what_differs(settings):
    cat = Catalogue(settings.data_dir)
    options = clarify_options([cat.by_id["D"], cat.by_id["E"]])
    assert [o["label"] for o in options] == ["pack of 1", "pack of 2"]
    assert options[0]["message"] == "pack of 1 wala"


def chat_client(settings, replies):
    model = FakeModel(replies)
    assistant = ShoppingAssistant(settings, model)
    service = ChatService(assistant, Responder(assistant.catalogue, model))
    return TestClient(create_app(service, settings))


def test_chat_api_returns_cards_reply_and_metrics(settings):
    parse = Extraction(
        sub_category="Running Shoes",
        product_line=Mention(text="CloudGo", evidence="CloudGo"),
    )
    client = chat_client(settings, [parse, Reply(reply="{P1} is {P1.price}.")])
    response = client.post(
        "/api/chat",
        json={"conversation_id": "test-convo-1", "message": "CloudGo blue running shoes price"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["action"] == "answer"
    assert body["text"] == "Acme CloudGo Running Shoes - Blue is ₹500."
    assert body["text_source"] == "model_verified"
    assert body["products"][0]["price"] == 500
    assert body["metrics"]["tokens_in"] == 20


def test_chat_api_validates_input(settings):
    client = chat_client(settings, [])
    assert (
        client.post("/api/chat", json={"conversation_id": "x", "message": "hi"}).status_code == 422
    )
    too_long = {"conversation_id": "test-convo-1", "message": "a" * 501}
    assert client.post("/api/chat", json=too_long).status_code == 422


def test_reset_clears_conversation_state(settings):
    client = chat_client(settings, [])
    response = client.post("/api/reset", json={"conversation_id": "test-convo-1"})
    assert response.json() == {"status": "reset"}


def test_exact_value_of_a_cited_product_may_be_typed(settings):
    assert write(settings, "{P1} costs ₹500, down from ₹700.").startswith("Acme CloudGo")


def test_reply_language_follows_the_shopper(settings):
    _, english = facts(settings, question="cloudgo shoes price?")
    _, hinglish = facts(settings, question="cloudgo shoes kitne ka hai")
    assert english.language() == "English"
    assert hinglish.language().startswith("Hinglish")


def test_a_wrong_match_count_is_rejected(settings):
    with pytest.raises(ReplyRejected, match="claims 5 matches"):
        write(settings, "5 products match, see {P1}.")
    assert write(settings, "1 product matches: {P1}.").endswith("Blue.")


def test_picked_option_resolves_exactly_and_keeps_earlier_requirements(settings):
    first = Extraction(
        sub_category="Lip Balm", product_line=Mention(text="PearlGo", evidence="PearlGo")
    )
    client = chat_client(settings, [first, Reply(reply="Which pack, {P1} or {P2}?")])
    asked = client.post(
        "/api/chat", json={"conversation_id": "pick-convo-1", "message": "PearlGo lip balm price"}
    ).json()
    assert asked["action"] == "clarify"
    picked = client.post(
        "/api/chat",
        json={
            "conversation_id": "pick-convo-1",
            "message": "pack of 2",
            "natural": False,
            "product_id": "E",
        },
    ).json()
    assert picked["action"] == "answer"
    assert [p["id"] for p in picked["products"]] == ["E"]


def test_budget_number_beside_a_count_is_not_a_count_claim(settings):
    text = write(settings, "₹500 ke andar 1 product hai: {P1}.", question="shoes 500 ke andar")
    assert text.endswith("Blue.")


def test_name_typed_before_the_placeholder_is_not_repeated(settings):
    text = write(settings, "Acme CloudGo {P1} is {P1.price}.")
    assert text == "Acme CloudGo Running Shoes - Blue is ₹500."


def test_products_endpoint_pages_and_searches_the_catalogue(settings):
    client = chat_client(settings, [])
    every = client.get("/api/products", params={"limit": 2}).json()
    assert every["total"] == 5 and len(every["items"]) == 2
    assert {"name": "Lip Balm", "count": 2} in every["categories"]
    found = client.get("/api/products", params={"q": "cloudgo green"}).json()
    assert [p["id"] for p in found["items"]] == ["B"]
    lips = client.get("/api/products", params={"category": "Lip Balm"}).json()
    assert {p["id"] for p in lips["items"]} == {"D", "E"}
    assert client.get("/api/products", params={"limit": 500}).status_code == 422


def test_situation_warns_about_out_of_stock_products(settings):
    from shopping.situations import describe

    cat = Catalogue(settings.data_dir)
    rows = [cat.by_id["A"], cat.by_id["C"]]  # A is out of stock, C is in stock
    result = {"action": "answer", "cited_policy_sections": []}
    text = describe(result, {"reason": "matching_options"}, rows, [])
    assert "{P1} is out of stock" in text
    assert "{P2}" not in text


def test_reply_language_follows_the_conversation_not_one_tap(settings):
    cat = Catalogue(settings.data_dir)
    facts_ = ReplyFacts("Men", "answer", [cat.by_id["A"]], {}, 1, [], "", "tshirt chahiye")
    assert facts_.language().startswith("Hinglish")


def test_counts_computed_into_the_situation_may_be_stated(settings):
    cat = Catalogue(settings.data_dir)
    situation = "Nothing matches. Without colour there are 2."
    facts_ = ReplyFacts("red shoes", "refuse", [], {}, 0, [], situation)
    responder = Responder(
        cat, FakeModel([Reply(reply="Red nahi hai, colour hatao toh 2 options hain.")])
    )
    assert "2 options" in responder.write(facts_)
