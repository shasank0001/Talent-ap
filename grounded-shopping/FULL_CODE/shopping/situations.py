"""Describe, in plain words chosen by code, what the engine decided and why.

The reply writer must convey this sentence faithfully; it is never left to infer the reason
for a refusal or clarification on its own.
"""

from .catalogue import field_value

FIELD_WORDS = {"price_inr": "price", "stock_status": "stock", "warranty_months": "warranty"}


def words(field: str) -> str:
    if field.startswith(("unlisted_information:", "unlisted_requirement:")):
        return field.split(":", 1)[1]
    return FIELD_WORDS.get(field, field.replace("_", " "))


def no_match(trace: dict, plan: dict) -> str:
    search = trace.get("search") if isinstance(trace.get("search"), dict) else {}
    errors = search.get("errors", [])
    unsold = (trace.get("extracted") or {}).get("not_sold_class", "none")
    if "unsupported_product_type" in errors or plan.get("unsupported_product"):
        kind = unsold.replace("_", " ") if unsold not in {"none", "other_not_sold"} else ""
        return f"The store does not sell {kind or 'this kind of product'}."
    if "unresolved_brand" in errors:
        return f"The catalogue has no products from the brand the shopper named ({plan['brand']})."
    if "unresolved_product_line" in errors:
        return f"The catalogue has no product called {plan['product_line']}."
    wanted = ", ".join(f"{words(c['field'])} {c['op']} {c['value']}" for c in plan["constraints"])
    return "No product in the catalogue matches all the requirements" + (
        f": {wanted}." if wanted else "."
    )


def unknown_fields(rows: list[dict], plan: dict) -> list[str]:
    asked = plan.get("requested_fields", [])
    return [f for f in asked if any(field_value(r, f) is None for r in rows) or ":" in f]


def stock_note(rows: list[dict]) -> str:
    """Name shown products that cannot be ordered or are nearly gone."""
    out = [f"{{P{i}}}" for i, r in enumerate(rows, 1) if r["stock_status"] == "out_of_stock"]
    low = [f"{{P{i}}}" for i, r in enumerate(rows, 1) if r["stock_status"] == "low_stock"]
    notes = []
    if out:
        notes.append(
            f"Tell the shopper that {', '.join(out)} is out of stock and cannot be ordered."
        )
    if low:
        notes.append(f"Mention that only a few of {', '.join(low)} are left.")
    return " ".join(notes)


def describe(result: dict, trace: dict, rows: list[dict], differing: list[str]) -> str:
    """The situation sentence, plus stock warnings for any products being shown."""
    situation = decision(result, trace, rows, differing)
    note = stock_note(rows) if result.get("action") != "refuse" else ""
    return f"{situation} {note}".strip()


def decision(result: dict, trace: dict, rows: list[dict], differing: list[str]) -> str:
    reason = trace.get("reason", "")
    plan = trace.get("effective_plan") or {}
    asked = ", ".join(words(f) for f in plan.get("requested_fields", [])) or "price"
    situations = {
        "policy_quoted_verbatim": "Answer the question from the policy quote.",
        "policy_gap": "The store policy does not say anything about this topic.",
        "matching_options": "{COUNT} products match; the cheapest few are listed below.",
        "exhaustive_numeric_ranking": f"{{P1}} is the {plan.get('intent', '').replace('_', ' ')}"
        " option among all matches.",
        "unique_or_shared_answer": f"Tell the shopper the {asked} of {{P1}}.",
        "comparison": "Compare the products' prices and say which is cheaper.",
        "comparison_target_missing": "One of the products to compare is not in the catalogue.",
        "requested_values_differ": "Several variants match and differ in "
        + (", ".join(words(f) for f in differing) or "price")
        + "; ask which one the shopper means.",
        "comparison_target_ambiguous": "One product in the comparison has several variants; "
        "ask which one the shopper means.",
        "pending_variant_not_resolved": "The reply did not pick one of the listed variants; "
        "ask again which one.",
    }
    if reason == "requested_field_unknown" or reason == "ranking_field_unknown":
        missing = ", ".join(words(f) for f in unknown_fields(rows, plan)) or asked
        return f"The catalogue does not state the {missing} for the product(s) shown."
    if reason == "no_matching_product":
        return no_match(trace, plan)
    if "warranty_months" in plan.get("requested_fields", []) and "3.1" in result.get(
        "cited_policy_sections", []
    ):
        return "No brand warranty is listed for {P1}; policy 3.1 says it then has none."
    return situations.get(reason, "Answer using the facts.")
