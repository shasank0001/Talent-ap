"""Generate a frozen held-out set in the hidden test's style, scored by the official evaluator.

Expected behaviour is computed from the catalogue and policy, never from a model. Product
lines named in any supplied dev/test question are excluded, so the set measures generality
rather than recall of tuned examples. Run once, then freeze: never tune on its failures.
"""

import argparse
import csv
import hashlib
import json
import random
import re
from collections import defaultdict
from pathlib import Path

SEED = 20261030
NOT_SOLD = [
    "samsung galaxy s24 ultra milega?",
    "dell inspiron laptop 16gb ram price",
    "LG 7 kg washing machine kitne ki hai",
    "microwave oven 20 litre dikhao",
    "wooden sofa set 3 seater",
    "diamond earrings for wife",
    "honda activa scooty ka rate",
    "cough syrup for kids milega kya",
    "toor dal 2 kg pack",
    "sunflower oil 5 litre can",
]
UNKNOWN_BRANDS = [
    ("adidas", "Running Shoes", "running shoes"),
    ("havells", "Electric Kettles", "kettle"),
    ("mamaearth", "Face Wash", "face wash"),
    ("skybags", "Backpacks", "backpack"),
    ("milton", "Water Bottles", "water bottle"),
    ("sujata", "Mixer Grinders", "mixer grinder"),
]
POLICY_ANSWERS = [
    ("30 din ke andar return kar sakte hai na? kitne din ka window hai", ["1.1"]),
    ("return pickup ke liye kuch paisa lagega kya", ["1.2"]),
    ("shoes return karne ke liye original box chahiye kya", ["1.3"]),
    ("galat colour ka saman aa gaya, ab kya karu", ["1.7"]),
    ("bangalore me delivery kitne din me hoti hai", ["2.2"]),
    ("order dispatch hone ke baad track kaise karu", ["2.4"]),
    ("trimmer gir ke toot gaya, warranty me cover hoga?", ["3.3"]),
    ("kaun kaun se payment options hai aapke paas", ["4.1"]),
    ("paise kat gaye par order place nahi hua", ["4.3"]),
    ("order abhi dispatch nahi hua, cancel karna hai", ["5.1"]),
    ("do coupon ek saath laga sakte hai?", ["7.3"]),
    ("customer care ka number kya hai", ["8.1"]),
]
POLICY_GAPS = [
    "kya aap AC ya geyser ka installation service bhi dete ho?",
    "bulk corporate order pe extra discount milta hai kya",
    "student discount milta hai kya",
    "saffron gift card kaise kharidu",
]
FILTER_TEMPLATES = [
    "{colour} {noun} dikhao",
    "{colour} colour ke {noun} options",
    "show {colour} {noun}",
]
BUDGET_TEMPLATES = [
    "{colour} {noun} {budget} ke andar",
    "{noun} under {budget} {colour} wala",
    "{budget} se kam me {colour} {noun} chahiye",
]
CHEAPEST_TEMPLATES = [
    "sabse sasta {colour} {noun} kaunsa hai",
    "cheapest {colour} {noun}?",
    "{colour} {noun} me lowest price wala batao",
]
LOOKUP_TEMPLATES = [
    "{name} kitne ka hai",
    "{name} ka price batao",
    "{name} price?",
    "{name} ka rate kya hai",
]
ATTRIBUTE_TEMPLATES = [
    "{name} {feature} hai kya?",
    "is {name} {feature}?",
    "{name} me {feature} hai?",
]
COMPARE_TEMPLATES = ["{a} ya {b}, kaunsa sasta hai?", "{a} vs {b} which is cheaper"]
ABSENT_TEMPLATES = ["{colour} {noun} hai kya?", "{colour} colour me {noun} milega?"]


def normalise(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def product_line(row: dict) -> str:
    words = row["title"][len(row["brand"]) :].split()
    line = words[:1]
    if len(words) > 2 and re.fullmatch(r"(?:\d+|[A-Z]\d+)", words[1]):
        line.append(words[1])
    return " ".join(line)


def noun(sub_category: str) -> str:
    """Shopper-style generic noun derived only from the catalogue's sub-category label."""
    return sub_category.split("&")[0].strip().lower()


def shopper_spelling(text: str, rng: random.Random) -> str:
    """Lowercase and sometimes split CamelCase names, as the pack warns shoppers do."""
    if rng.random() < 0.4:
        text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    return text.lower()


class HeldoutBuilder:
    def __init__(self, data_dir: Path, rng: random.Random):
        self.rng = rng
        self.rows = [json.loads(line) for line in (data_dir / "catalogue.jsonl").open()]
        texts = []
        for name in ("questions_dev.csv", "questions_test.csv"):
            with (data_dir / name).open() as handle:
                texts += [r["question_text"] for r in csv.DictReader(handle)]
        mentioned = normalise(" ".join(texts))
        self.groups: dict[tuple, list[dict]] = defaultdict(list)
        for row in self.rows:
            line = product_line(row)
            if normalise(line) not in mentioned:
                self.groups[(row["brand"], line, row["sub_category"])].append(row)
        self.by_category: dict[str, list[dict]] = defaultdict(list)
        for row in self.rows:
            self.by_category[row["sub_category"]].append(row)
        self.items: list[dict] = []
        self.used: set[tuple] = set()

    def add(self, text: str, truth: dict, conversation: str | None = None, turn: int = 1) -> None:
        number = len(self.items) + 1
        self.items.append(
            {
                "question_id": f"H-{number:03d}",
                "conversation_id": conversation or f"HC-{number:03d}",
                "turn": turn,
                "question_text": text,
                "acceptable_product_ids": [],
                "required_facts": [],
                "clarify_candidate_ids": [],
                "policy_sections": [],
                "notes": "generated from catalogue/policy by make_heldout.py",
                "reference_answer": "",
                **truth,
            }
        )

    def fresh_groups(self, predicate) -> list[tuple]:
        keys = [k for k, rows in self.groups.items() if k not in self.used and predicate(rows)]
        self.rng.shuffle(keys)
        return keys

    def name(self, row: dict, with_colour: bool) -> str:
        parts = [row["brand"], product_line(row), noun(row["sub_category"])]
        if with_colour:
            parts.insert(2, row["attributes"]["colour"])
        return shopper_spelling(" ".join(parts), self.rng)

    def unique_by_colour(self, rows: list[dict]) -> list[dict]:
        counts = defaultdict(int)
        for row in rows:
            counts[row["attributes"].get("colour")] += 1
        return [
            r
            for r in rows
            if r["attributes"].get("colour") and counts[r["attributes"]["colour"]] == 1
        ]

    def lookups(self, count: int) -> None:
        for key in self.fresh_groups(lambda rows: bool(self.unique_by_colour(rows)))[:count]:
            self.used.add(key)
            row = self.rng.choice(self.unique_by_colour(self.groups[key]))
            text = self.rng.choice(LOOKUP_TEMPLATES).format(name=self.name(row, True))
            pid = row["product_id"]
            self.add(
                text,
                {
                    "expected_action": "answer",
                    "question_type": "answer_lookup",
                    "acceptable_product_ids": [pid],
                    "required_facts": [
                        {"product_id": pid, "field": "price_inr", "value": row["price_inr"]}
                    ],
                },
            )

    def boolean_keys(self, category: str) -> dict[str, int]:
        counts: dict[str, int] = defaultdict(int)
        for row in self.by_category[category]:
            for key, value in row["attributes"].items():
                if isinstance(value, bool):
                    counts[key] += 1
        return counts

    def attributes(self, answer_count: int, unknown_count: int) -> None:
        answered = unknown = 0
        for key in self.fresh_groups(lambda rows: bool(self.unique_by_colour(rows))):
            if answered >= answer_count and unknown >= unknown_count:
                break
            row = self.rng.choice(self.unique_by_colour(self.groups[key]))
            keys = self.boolean_keys(row["sub_category"])
            present = [k for k in keys if k in row["attributes"]]
            share = len(self.by_category[row["sub_category"]])
            absent = [k for k, n in keys.items() if k not in row["attributes"] and n >= 0.3 * share]
            pid = row["product_id"]
            if present and answered < answer_count:
                field = self.rng.choice(present)
                truth = {
                    "expected_action": "answer",
                    "question_type": "answer_attribute",
                    "acceptable_product_ids": [pid],
                    "required_facts": [
                        {"product_id": pid, "field": field, "value": row["attributes"][field]}
                    ],
                }
                answered += 1
            elif absent and unknown < unknown_count:
                field = self.rng.choice(absent)
                truth = {"expected_action": "refuse", "question_type": "refuse_unanswerable"}
                unknown += 1
            else:
                continue
            self.used.add(key)
            feature = field.replace("_", " ")
            text = self.rng.choice(ATTRIBUTE_TEMPLATES).format(
                name=self.name(row, True), feature=feature
            )
            self.add(text, truth)

    def clarifications(self, count: int) -> None:
        def ambiguous(rows):
            return 2 <= len(rows) <= 6 and len({r["price_inr"] for r in rows}) > 1

        for key in self.fresh_groups(ambiguous)[:count]:
            self.used.add(key)
            rows = self.groups[key]
            text = self.rng.choice(LOOKUP_TEMPLATES).format(name=self.name(rows[0], False))
            self.add(
                text,
                {
                    "expected_action": "clarify",
                    "question_type": "clarify_ambiguous",
                    "clarify_candidate_ids": sorted(r["product_id"] for r in rows),
                },
            )

    def colour_sets(self, low: int, high: int) -> list[tuple[str, str, list[dict]]]:
        found = []
        for category, rows in self.by_category.items():
            colours = defaultdict(list)
            for row in rows:
                if row["attributes"].get("colour"):
                    colours[row["attributes"]["colour"]].append(row)
            found += [(category, c, m) for c, m in colours.items() if low <= len(m) <= high]
        self.rng.shuffle(found)
        return found

    def filters(self, plain: int, budget: int) -> None:
        for category, colour, rows in self.colour_sets(2, 8)[:plain]:
            text = self.rng.choice(FILTER_TEMPLATES).format(colour=colour, noun=noun(category))
            ids = sorted(r["product_id"] for r in rows)
            self.add(
                text,
                {
                    "expected_action": "answer",
                    "question_type": "answer_filter",
                    "acceptable_product_ids": ids,
                },
            )
        added = 0
        for category, colour, rows in self.colour_sets(4, 15)[plain:]:
            prices = sorted(r["price_inr"] for r in rows)
            limit = int(round(prices[len(prices) // 2] / 100.0) * 100)
            matching = [r for r in rows if r["price_inr"] < limit]
            if not matching or limit in prices:
                continue
            template = self.rng.choice(BUDGET_TEMPLATES)
            text = template.format(colour=colour, noun=noun(category), budget=limit)
            ids = sorted(r["product_id"] for r in matching)
            self.add(
                text,
                {
                    "expected_action": "answer",
                    "question_type": "answer_filter",
                    "acceptable_product_ids": ids,
                },
            )
            added += 1
            if added == budget:
                break

    def cheapest(self, count: int) -> None:
        added = 0
        for category, colour, rows in self.colour_sets(3, 20):
            low = min(r["price_inr"] for r in rows)
            best = [r for r in rows if r["price_inr"] == low]
            if len(best) != 1:
                continue
            pid = best[0]["product_id"]
            text = self.rng.choice(CHEAPEST_TEMPLATES).format(colour=colour, noun=noun(category))
            self.add(
                text,
                {
                    "expected_action": "answer",
                    "question_type": "answer_superlative",
                    "acceptable_product_ids": [pid],
                    "required_facts": [{"product_id": pid, "field": "price_inr", "value": low}],
                },
            )
            added += 1
            if added == count:
                break

    def comparisons(self, count: int) -> None:
        singles = defaultdict(list)
        for key in self.fresh_groups(lambda rows: len(rows) == 1):
            singles[key[2]].append(key)
        categories = [c for c, keys in singles.items() if len(keys) >= 2]
        self.rng.shuffle(categories)
        for category in categories[:count]:
            first, second = singles[category][:2]
            a, b = self.groups[first][0], self.groups[second][0]
            if a["price_inr"] == b["price_inr"]:
                continue
            self.used.update({first, second})
            text = self.rng.choice(COMPARE_TEMPLATES).format(
                a=self.name(a, False), b=self.name(b, False)
            )
            ids = sorted([a["product_id"], b["product_id"]])
            facts = [
                {"product_id": r["product_id"], "field": "price_inr", "value": r["price_inr"]}
                for r in (a, b)
            ]
            self.add(
                text,
                {
                    "expected_action": "answer",
                    "question_type": "answer_compare",
                    "acceptable_product_ids": ids,
                    "required_facts": facts,
                },
            )

    def refusals(self, absent_count: int) -> None:
        for text in NOT_SOLD:
            self.add(
                text, {"expected_action": "refuse", "question_type": "refuse_out_of_catalogue"}
            )
        for brand, _, phrase in UNKNOWN_BRANDS:
            self.add(
                f"{brand} {phrase} dikhao",
                {"expected_action": "refuse", "question_type": "refuse_out_of_catalogue"},
            )
        palette = sorted(
            {r["attributes"]["colour"] for r in self.rows if r["attributes"].get("colour")}
        )
        categories = sorted(self.by_category)
        self.rng.shuffle(categories)
        added = 0
        for category in categories:
            present = {r["attributes"].get("colour") for r in self.by_category[category]}
            if None in present and len(present) == 1:
                continue
            missing = [c for c in palette if c not in present]
            if not missing:
                continue
            colour = self.rng.choice(missing)
            text = self.rng.choice(ABSENT_TEMPLATES).format(colour=colour, noun=noun(category))
            self.add(
                text, {"expected_action": "refuse", "question_type": "refuse_out_of_catalogue"}
            )
            added += 1
            if added == absent_count:
                break

    def policies(self) -> None:
        for text, sections in POLICY_ANSWERS:
            self.add(
                text,
                {
                    "expected_action": "answer",
                    "question_type": "answer_policy",
                    "policy_sections": sections,
                },
            )
        for text in POLICY_GAPS:
            self.add(text, {"expected_action": "refuse", "question_type": "refuse_policy_gap"})

    def conversations(self, count: int) -> None:
        for index, (category, colour, rows) in enumerate(self.colour_sets(4, 9)[:count], start=1):
            conversation = f"HCONV-{index}"
            ids = sorted(r["product_id"] for r in rows)
            first = self.rng.choice(FILTER_TEMPLATES).format(colour=colour, noun=noun(category))
            self.add(
                first,
                {
                    "expected_action": "answer",
                    "question_type": "answer_filter",
                    "acceptable_product_ids": ids,
                },
                conversation,
                1,
            )
            low = min(r["price_inr"] for r in rows)
            best = sorted(r["product_id"] for r in rows if r["price_inr"] == low)
            facts = [{"product_id": p, "field": "price_inr", "value": low} for p in best[:1]]
            second = self.rng.choice(["inme sabse sasta kaunsa hai?", "in me se cheapest kaunsa?"])
            self.add(
                second,
                {
                    "expected_action": "answer",
                    "question_type": "answer_superlative",
                    "acceptable_product_ids": best,
                    "required_facts": facts,
                },
                conversation,
                2,
            )

    def build(self) -> list[dict]:
        self.lookups(18)
        self.attributes(12, 10)
        self.clarifications(24)
        self.comparisons(6)
        self.filters(6, 6)
        self.cheapest(8)
        self.refusals(6)
        self.policies()
        self.conversations(4)
        return self.items


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    if (args.out_dir / "truth.jsonl").exists():
        raise SystemExit("Held-out set already frozen; refusing to overwrite it.")
    items = HeldoutBuilder(args.data_dir, random.Random(SEED)).build()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / "questions.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, ["question_id", "conversation_id", "turn", "question_text"])
        writer.writeheader()
        writer.writerows({k: item[k] for k in writer.fieldnames} for item in items)
    (args.out_dir / "truth.jsonl").write_text(
        "".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items)
    )
    counts = defaultdict(int)
    for item in items:
        counts[item["question_type"]] += 1
    freeze = {
        "seed": SEED,
        "questions": len(items),
        "by_type": dict(sorted(counts.items())),
        "sha256": {
            name: hashlib.sha256((args.out_dir / name).read_bytes()).hexdigest()
            for name in ("questions.csv", "truth.jsonl")
        },
        "rule": "Frozen before V2.2 implementation. Never tune on its failures.",
    }
    (args.out_dir / "freeze.json").write_text(json.dumps(freeze, indent=2) + "\n")
    print(json.dumps(freeze, indent=2))


if __name__ == "__main__":
    main()
