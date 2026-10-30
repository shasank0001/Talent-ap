"""Generate fresh source-derived regression questions, never runtime answer tables."""

import csv
import json
import random
from collections import Counter
from pathlib import Path

from shopping.catalogue import Catalogue, normalise, product_line
from shopping.config import Settings


def main():
    settings = Settings()
    catalogue = Catalogue(settings.data_dir)
    original_questions = " ".join(
        (settings.data_dir / f"questions_{split}.csv").read_text() for split in ["dev", "test"]
    )
    counts = Counter(r["title"] for r in catalogue.rows)
    eligible = [
        r
        for r in catalogue.rows
        if counts[r["title"]] == 1
        and normalise(product_line(r)) not in normalise(original_questions)
    ]
    sample = random.Random(71).sample(eligible, 16)
    questions, truth = [], []

    def add(text, action, products=(), facts=(), conversation=None, turn=1, kind="answer_lookup"):
        qid = f"V2-CHECK-{len(questions) + 1:03}"
        cid = conversation or qid
        question = {"question_id": qid, "conversation_id": cid, "turn": turn, "question_text": text}
        questions.append(question)
        truth.append(
            {
                **question,
                "expected_action": action,
                "question_type": kind,
                "acceptable_product_ids": [r["product_id"] for r in products],
                "required_facts": list(facts),
                "clarify_candidate_ids": [],
                "policy_sections": [],
                "reference_answer": "Derived by exact catalogue filtering; this is a synthetic regression case, not an official test label.",
            }
        )

    for row in sample[:8]:
        add(
            f"What is the selling price of {row['title']}?",
            "answer",
            [row],
            [{"product_id": row["product_id"], "field": "price_inr", "value": row["price_inr"]}],
        )
    categories = random.Random(73).sample(catalogue.sub_categories, 8)
    for category in categories:
        minimum = min(r["price_inr"] for r in catalogue.rows if r["sub_category"] == category)
        add(f"Show me {category} under {minimum} INR", "refuse", kind="refuse_no_match")
    for row in sample[8:]:
        add(
            f"What is the country of manufacture for {row['title']}?",
            "refuse",
            kind="refuse_unanswerable",
        )
    for index, category in enumerate(["Running Shoes", "Kurtas", "Wireless Earbuds", "Backpacks"]):
        add(
            f"Do you have OutsideBrand{chr(65 + index)} {category}?",
            "refuse",
            kind="refuse_out_of_catalogue",
        )
    for index, (category, material) in enumerate(
        [
            ("Kurtas", "linen"),
            ("Yoga Mats", "TPE"),
            ("Electric Kettles", "glass"),
            ("T-Shirts", "cotton"),
        ]
    ):
        pool = [
            r
            for r in catalogue.rows
            if r["sub_category"] == category and r["attributes"].get("material") == material
        ]
        cid = f"V2-CHECK-CONVERSATION-{index}"
        add(
            f"Show me {material} {category}", "answer", pool, conversation=cid, kind="answer_filter"
        )
        colours = Counter(r["attributes"].get("colour") for r in pool)
        colour = max((c for c in colours if c), key=lambda c: (colours[c], c))
        pool = [r for r in pool if r["attributes"].get("colour") == colour]
        add(f"Only {colour}", "answer", pool, conversation=cid, turn=2, kind="answer_filter")
        price = min(r["price_inr"] for r in pool)
        winners = sorted(
            (r for r in pool if r["price_inr"] == price), key=lambda r: r["product_id"]
        )
        add(
            "Among these, which is cheapest?",
            "answer",
            winners,
            [{"product_id": winners[0]["product_id"], "field": "price_inr", "value": price}],
            conversation=cid,
            turn=3,
            kind="answer_superlative",
        )
    out = Path(__file__).parent / "results/v2_fresh_challenge"
    out.mkdir(exist_ok=True)
    with (out / "questions.csv").open("w") as f:
        writer = csv.DictWriter(
            f, fieldnames=["question_id", "conversation_id", "turn", "question_text"]
        )
        writer.writeheader()
        writer.writerows(questions)
    (out / "truth.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in truth) + "\n"
    )
    (out / "provenance.json").write_text(
        json.dumps(
            {
                "n_questions": len(questions),
                "random_seeds": [71, 73],
                "kind": "synthetic catalogue-derived regression challenge",
                "official": False,
                "named_product_lines_exclude_original_question_mentions": True,
                "uses_answer_keys": False,
            },
            indent=2,
        )
    )
    print(out, len(questions))


if __name__ == "__main__":
    main()
