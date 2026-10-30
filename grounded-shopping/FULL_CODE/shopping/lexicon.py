"""Shopper vocabulary derived from the catalogue plus a small, reviewable general glossary.

Nothing here is tuned to individual questions: category names, field names and attribute
values come from the catalogue; `glossary.json` adds everyday English/Hindi words.
"""

import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

GLOSSARY_PATH = Path(__file__).with_name("glossary.json")
UNIT_SUFFIXES = {
    "l": r"l|ltr|litres?|liters?",
    "ml": r"ml",
    "mah": r"mah",
    "w": r"w|watts?",
    "mm": r"mm",
    "cm": r"cm",
    "in": r"inch(?:es)?|in|\"",
    "kg": r"kg|kgs",
    "g": r"g|gm|grams?",
    "m": r"m|metres?|meters?",
    "hours": r"hours?|hrs?|h",
    "months": r"months?",
}


@lru_cache(maxsize=1)
def load_glossary(path: Path = GLOSSARY_PATH) -> dict:
    return json.loads(path.read_text())


def term_pattern(terms: list[str]) -> str:
    """Whole-word alternatives with an optional plural, longest first."""
    parts = sorted({t.lower() for t in terms if t}, key=len, reverse=True)
    return r"\b(?:" + "|".join(re.escape(p) + r"(?:s|es)?" for p in parts) + r")\b"


def name_variants(sub_category: str) -> list[str]:
    """Singular/plural and '&'-split forms of a catalogue sub-category label."""
    variants = []
    for part in re.split(r"\s*&\s*", sub_category):
        words = part.lower().replace("-", " ")
        variants.append(words)
        variants.append(re.sub(r"(?:e?s)$", "", words))
    return [v for v in variants if len(v) >= 3]


class Lexicon:
    def __init__(self, rows: list[dict], glossary: dict | None = None):
        self.glossary = glossary or load_glossary()
        categories = sorted({r["sub_category"] for r in rows})
        terms = defaultdict(set)
        for category in categories:
            terms[category].update(name_variants(category))
            terms[category].update(self.glossary["category_terms"].get(category, []))
        self.category_patterns = {c: re.compile(term_pattern(sorted(t))) for c, t in terms.items()}
        self.value_hints = self._distinctive_values(rows)
        self.not_sold = {
            label: re.compile(term_pattern(words))
            for label, words in self.glossary["not_sold_terms"].items()
        }
        self.preferences = [tuple(p) for p in self.glossary["category_preferences"]]
        self.field_patterns = {
            field: re.compile(term_pattern([*words, field.replace("_", " ")]))
            for field, words in self.glossary["field_terms"].items()
        }

    @staticmethod
    def _distinctive_values(rows: list[dict]) -> dict[str, str]:
        """String attribute values (5+ letters) that occur in exactly one category."""
        seen: dict[str, set] = defaultdict(set)
        for row in rows:
            for field, value in row["attributes"].items():
                if field == "colour":
                    continue
                for item in value if isinstance(value, list) else [value]:
                    if isinstance(item, str) and len(item) >= 5 and not item[0].isdigit():
                        seen[item.lower()].add(row["sub_category"])
        return {value: next(iter(cats)) for value, cats in seen.items() if len(cats) == 1}

    def category_hints(self, text: str) -> list[str]:
        """Categories explicitly named by shopper wording (strong evidence)."""
        low = text.lower()
        hints = [c for c, pattern in self.category_patterns.items() if pattern.search(low)]
        for preferred, other in self.preferences:
            if preferred in hints and other in hints:
                hints.remove(other)
        return hints

    def value_category_hints(self, text: str) -> list[str]:
        """Categories implied by a distinctive attribute value (weak evidence)."""
        low = text.lower()
        return sorted(
            {c for v, c in self.value_hints.items() if re.search(r"\b" + re.escape(v) + r"\b", low)}
        )

    def not_sold_class(self, text: str) -> str:
        low = text.lower()
        if "laptops" in self.not_sold and self.not_sold["laptops"].search(low):
            accessory = term_pattern(self.glossary["laptop_accessory_terms"])
            if re.search(accessory, low):
                return ""
        for label, pattern in self.not_sold.items():
            if pattern.search(low):
                return label
        return ""

    def requested_fields(self, text: str, category_fields: set[str]) -> list[str]:
        """Facts the shopper asks about. A fact the category never records is still asked:
        the engine then answers that the catalogue does not specify it."""
        low = text.lower()
        # Product-type words are not feature questions: "face wash" does not ask about care.
        for pattern in self.category_patterns.values():
            low = pattern.sub(" ", low)
        fields = [field for field, pattern in self.field_patterns.items() if pattern.search(low)]
        # A generic field name typed by the shopper ("warranty", "battery life hours").
        for field in sorted(category_fields):
            words = field.replace("_", " ")
            if (
                field not in fields
                and len(words) >= 5
                and re.search(r"\b" + re.escape(words) + r"\b", low)
            ):
                fields.append(field)
        return fields

    def terms(self, key: str) -> list[str]:
        return self.glossary[key]

    def gender(self, text: str) -> str:
        low = text.lower()
        for canonical, words in self.glossary["gender_terms"].items():
            if re.search(term_pattern(words), low):
                return canonical
        return ""


def unit_fields(category_fields: set[str]) -> dict[str, list[str]]:
    """Map unit regexes to numeric catalogue fields by their suffix (capacity_l -> litres)."""
    mapping: dict[str, list[str]] = defaultdict(list)
    for field in sorted(category_fields):
        suffix = field.rsplit("_", 1)[-1]
        if suffix in UNIT_SUFFIXES and "_" in field:
            mapping[UNIT_SUFFIXES[suffix]].append(field)
    return dict(mapping)
