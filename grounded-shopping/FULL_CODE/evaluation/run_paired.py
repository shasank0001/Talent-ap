"""Paired-language evaluation: the same intent in English, Hinglish and Devanagari should
produce the same search.

Each variant runs as a fresh conversation through the web ChatService (parser, normalisation,
guide and recipient rules) with natural wording off. The final turn is scored on:

- route: product, policy or both, as expected;
- plan: the products the final plan matches equal the products the expected plan matches
  (so equivalent forms such as lt/lte or "glass" vs "glass, not plastic" agree), plus the
  ranking intent where one is expected; an unsupported request must be refused;
- language: the reply language the app selects (English, or Hindi/Hinglish).

Usage:
  python evaluation/run_paired.py --check          # validate expected plans, no model needed
  python evaluation/run_paired.py --out results/paired/v2_2
"""

import argparse
import hashlib
import json
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shopping.catalogue import Catalogue  # noqa: E402
from shopping.config import Settings  # noqa: E402
from shopping.schema import Constraint, QueryPlan  # noqa: E402

CASES = Path(__file__).parent / "paired" / "cases.json"
LANGUAGES = ("en", "hi_latn", "hi_deva")
SWAPS = {"lt": "lte", "lte": "lt", "gt": "gte", "gte": "gt"}


def load_cases(path: Path) -> list[dict]:
    return json.loads(path.read_text())["cases"]


def expected_plan(spec: dict) -> QueryPlan:
    return QueryPlan(
        sub_category=spec["sub_category"],
        intent=spec.get("intent", "browse"),
        constraints=[Constraint(**c) for c in spec["constraints"]],
    )


def expected_sets(cat: Catalogue, spec: dict) -> list[set[str]]:
    """Matched IDs for the plan and for strict/inclusive variants of each numeric bound."""
    plan = expected_plan(spec)
    sets = [ids(cat, plan)]
    for i, c in enumerate(plan.constraints):
        if c.op in SWAPS:
            alt = plan.model_copy(deep=True)
            alt.constraints[i].op = SWAPS[c.op]
            sets.append(ids(cat, alt))
    return sets


def ids(cat: Catalogue, plan: QueryPlan) -> set[str]:
    rows, _ = cat.search(plan)
    return {r["product_id"] for r in rows}


def check(cat: Catalogue, cases: list[dict]) -> int:
    """Every expected plan must match something and differ from the bare category."""
    problems = 0
    for case in cases:
        spec = case["expect"].get("plan")
        missing = [lang for lang in LANGUAGES if lang not in case["variants"]]
        lengths = {len(case["variants"][lang]) for lang in LANGUAGES if lang in case["variants"]}
        if missing or len(lengths) != 1:
            print(f"{case['id']}: variants missing {missing} or differing turn counts")
            problems += 1
        if not spec:
            continue
        matched = ids(cat, expected_plan(spec))
        whole = ids(cat, QueryPlan(sub_category=spec["sub_category"]))
        note = ""
        if not matched:
            note = "matches nothing"
        elif spec["constraints"] and matched == whole:
            note = "constraints do not narrow the category"
        print(f"{case['id']}: {len(matched)}/{len(whole)} {note}")
        problems += bool(note)
    return problems


def language(service, conversation_id: str, message: str) -> str:
    return "hindi" if service.hinglish(conversation_id, message) else "english"


def run_variant(service, cat, case: dict, lang: str) -> dict:
    from shopping.schema import Conversation

    conversation_id = f"{case['id']}:{lang}"
    service.reset(conversation_id)
    turns = case["variants"][lang]
    captured: dict = {}
    respond = service.assistant.respond

    def capture(*args, **kwargs):
        result, trace = respond(*args, **kwargs)
        captured.update(result=result, trace=trace)
        return result, trace

    service.assistant.respond = capture
    started = time.perf_counter()
    try:
        for message in turns:
            service.reply(conversation_id, message, natural=False)
    finally:
        service.assistant.respond = respond
    seconds = time.perf_counter() - started
    trace, result = captured["trace"], captured["result"]
    effective = trace.get("effective_plan") or {}
    state = service.assistant.conversations.get(conversation_id, Conversation())
    plan = state.plan
    expect = case["expect"]
    route = effective.get("route")
    row = {
        "id": case["id"],
        "lang": lang,
        "origin": case["origin"],
        "tags": case["tags"],
        "turns": turns,
        "action": result.get("action"),
        "reason": trace.get("reason"),
        "route": route,
        "route_ok": route in expect["route"],
        "plan": plan.model_dump(include={"sub_category", "intent", "constraints"})
        if plan
        else None,
        "seconds": round(seconds, 2),
    }
    if expect.get("unsupported"):
        row["plan_ok"] = bool(effective.get("unsupported_product")) or (
            result.get("action")
            in {
                "refuse",
                "clarify",
            }
            and not result.get("cited_product_ids")
        )
    elif expect.get("plan"):
        spec = expect["plan"]
        wanted = expected_sets(cat, spec)
        got = ids(cat, plan) if plan and route != "policy" else set()
        same = any(got == w for w in wanted)
        intent_ok = "intent" not in spec or (plan is not None and plan.intent == spec["intent"])
        row.update(
            plan_ok=same and intent_ok,
            matched=len(got),
            expected=len(wanted[0]),
            missing=len(wanted[0] - got),
            extra=len(got - wanted[0]),
            intent_ok=intent_ok,
        )
    want_lang = expect.get("reply_language", {}).get(lang) or (
        "english" if lang == "en" else "hindi"
    )
    row["reply_language"] = language(service, conversation_id, turns[-1])
    row["language_ok"] = row["reply_language"] == want_lang
    checks = [row["route_ok"], row["language_ok"]] + ([row["plan_ok"]] if "plan_ok" in row else [])
    row["pass"] = all(checks)
    return row


def rate(rows: list[dict], key: str) -> dict:
    scored = [r[key] for r in rows if key in r]
    return {"pass": sum(scored), "of": len(scored)}


def summarise(rows: list[dict]) -> dict:
    by_case = defaultdict(dict)
    for r in rows:
        by_case[r["id"]][r["lang"]] = r["pass"]
    complete = {k: v for k, v in by_case.items() if len(v) == len(LANGUAGES)}
    keys = ("pass", "plan_ok", "route_ok", "language_ok")
    groups: dict[str, dict] = {}
    for name, select in [
        *[(f"lang:{lang}", lambda r, lang=lang: r["lang"] == lang) for lang in LANGUAGES],
        ("origin:new", lambda r: r["origin"] == "new"),
        ("origin:review", lambda r: r["origin"] == "review"),
        *[
            (f"tag:{t}", lambda r, t=t: t in r["tags"])
            for t in sorted({t for r in rows for t in r["tags"]})
        ],
    ]:
        subset = [r for r in rows if select(r)]
        groups[name] = {k: rate(subset, k) for k in keys}
    return {
        "variants": len(rows),
        "overall": {k: rate(rows, k) for k in keys},
        "cases_all_languages_pass": sum(all(v.values()) for v in complete.values()),
        "cases_consistent_outcome": sum(len(set(v.values())) == 1 for v in complete.values()),
        "cases": len(complete),
        "groups": groups,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--only", nargs="*", help="Case IDs to run")
    parser.add_argument("--base-url")
    parser.add_argument("--model")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    settings = Settings()
    for key in ("base_url", "model"):
        if getattr(args, key):
            settings = replace(settings, **{key: getattr(args, key)})
    cases = load_cases(args.cases)
    if args.only:
        cases = [c for c in cases if c["id"] in set(args.only)]
    if args.check:
        sys.exit(1 if check(Catalogue(settings.data_dir), cases) else 0)
    if not args.out:
        parser.error("--out is required unless --check")

    from shopping.dialogue import Dialogue
    from shopping.engine import ShoppingAssistant
    from shopping.llm import LocalModel
    from shopping.presentation import ChatService

    local = threading.local()

    def run(item):
        if not hasattr(local, "service"):
            model = LocalModel(settings, None)
            assistant = ShoppingAssistant(settings, model)
            local.service = ChatService(assistant, None, Dialogue(model, assistant.catalogue))
        case, lang = item
        return run_variant(local.service, local.service.assistant.catalogue, case, lang)

    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    started = time.perf_counter()
    with (
        (args.out / "results.jsonl").open("w") as out,
        ThreadPoolExecutor(max_workers=args.workers) as pool,
    ):
        items = [(case, lang) for case in cases for lang in LANGUAGES]
        for row in pool.map(run, items):
            rows.append(row)
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            mark = "PASS" if row["pass"] else "FAIL"
            print(
                f"{mark} {row['id']} {row['lang']:8} route={row['route']} "
                f"plan={row.get('plan_ok', '-')} lang={row['reply_language']}",
                flush=True,
            )
    summary = summarise(rows)
    summary["cases_sha256"] = hashlib.sha256(args.cases.read_bytes()).hexdigest()
    summary["model"] = settings.model
    summary["normalization_mode"] = settings.normalization_mode
    summary["conflict_fallback"] = settings.conflict_fallback
    summary["workers"] = args.workers
    summary["wall_seconds"] = time.perf_counter() - started
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: summary[k] for k in summary if k != "groups"}, indent=2))


if __name__ == "__main__":
    main()
