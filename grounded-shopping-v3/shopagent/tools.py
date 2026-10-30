"""Read-only deterministic tools, result handles, pending tasks and factual rendering."""

import json
from dataclasses import dataclass, field

from .catalogue import norm, quote_present, value


@dataclass
class Session:
    results: dict = field(default_factory=dict)
    active: str = ""
    pending: str = ""
    compare_ids: list = field(default_factory=list)
    history: list = field(default_factory=list)
    requirements: list = field(default_factory=list)
    counter: int = 0


class Tools:
    def __init__(self, catalogue, session, understanding, question):
        self.cat, self.session, self.u, self.question = catalogue, session, understanding, question
        self.policy_read = False
        self.policy_goals = set()
        self.used = []
        self.observations = []
        self.seen_calls = set()
        self.evidence = "\n".join(
            [question, understanding.english_request]
            + understanding.goals
            + understanding.requirements
        )
        self.selected = None

    def add(self, kind, rows, query=None, fields=None, goal=0, **extra):
        s = self.session
        s.counter += 1
        rid = f"r{s.counter}"
        data = {
            "id": rid,
            "kind": kind,
            "ids": [r["product_id"] for r in rows],
            "query": query,
            "fields": fields or ["price_inr", "stock_status"],
            "goal": goal,
            **extra,
        }
        s.results[rid] = data
        self.used.append(rid)
        return self.view(data)

    def view(self, result):
        rows = [self.cat.by_id[p] for p in result["ids"]]
        fields = result["fields"]
        wanted = set(fields) | {f["field"] for f in (result.get("query") or {}).get("filters", [])}
        out = {k: v for k, v in result.items() if k not in {"ids"}}
        out["count"] = len(rows)
        out["examples"] = [
            {
                "product_id": r["product_id"],
                "title": r["title"],
                "facts": {f: value(r, f) for f in sorted(wanted)},
            }
            for r in rows[:5]
        ]
        out["unknown_fields"] = [f for f in fields if any(value(r, f) is None for r in rows)]
        if not rows:
            out["status"] = "no_matches"
        elif result.get("ambiguous"):
            out["status"] = "ambiguous_target"
        elif (result.get("query") or {}).get("intent") == "lookup" and len(
            {json.dumps([value(r, f) for f in fields], sort_keys=True) for r in rows}
        ) > 1:
            out["status"] = "variants_differ"
        else:
            out["status"] = "supported" if not out["unknown_fields"] else "some_information_unknown"
        return out

    def execute(self, action):
        try:
            signature = json.dumps(action.model_dump(), sort_keys=True)
            if signature in self.seen_calls:
                raise ValueError(
                    "Identical tool call already attempted this turn. Use its evidence or change strategy without relaxing requirements."
                )
            self.seen_calls.add(signature)
            result = self._execute(action)
            self.observations.append(
                {
                    "tool": action.tool,
                    "arguments": action.model_dump(exclude={"tool"}),
                    "result": result,
                }
            )
            return result
        except (ValueError, KeyError, TypeError) as exc:
            result = {
                "error": str(exc),
                "instruction": "Correct the tool argument without relaxing a real requirement.",
            }
            self.observations.append(
                {
                    "tool": action.tool,
                    "arguments": action.model_dump(exclude={"tool"}),
                    "result": result,
                }
            )
            return result

    def _execute(self, a):
        s = self.session
        if a.tool == "schema":
            return self.cat.schema(a.category)
        if a.tool == "discover":
            return {
                "candidates": self.cat.discover(a.query),
                "warning": "Not a unique product selection. Use exact filters and preserve ambiguity.",
            }
        if a.tool == "policy":
            self.policy_read = True
            self.policy_goals.add(a.goal)
            return {"complete_policy": self.cat.policy_text}
        if a.tool == "search":
            return self.search(a)
        if a.tool == "details":
            r = s.results[a.result_id]
            return self.add(
                "details",
                [self.cat.by_id[p] for p in r["ids"]],
                r.get("query"),
                a.fields,
                r["goal"],
                parents=[a.result_id],
            )
        if a.tool == "rank":
            r = s.results[a.result_id]
            rows = [self.cat.by_id[p] for p in r["ids"]]
            known = [row for row in rows if value(row, a.field) is not None]
            if not rows:
                return self.add(
                    "rank",
                    [],
                    r.get("query"),
                    r["fields"],
                    r["goal"],
                    parents=[a.result_id],
                    rank_field=a.field,
                    rank_order=a.order,
                )
            if not known:
                raise ValueError("Ranking value is unknown for all matching products")
            best = (min if a.order == "asc" else max)(value(row, a.field) for row in known)
            winners = [row for row in known if value(row, a.field) == best]
            return self.add(
                "rank",
                winners,
                r.get("query"),
                list(dict.fromkeys([a.field] + r["fields"])),
                r["goal"],
                parents=[a.result_id],
                rank_field=a.field,
                rank_order=a.order,
                source_count=len(rows),
            )
        if a.tool == "compare":
            if len(set(a.result_ids)) < 2:
                raise ValueError("A comparison requires at least two independent targets")
            records = [s.results[rid] for rid in a.result_ids]
            if any(r["kind"] == "compare" for r in records):
                raise ValueError("Compare individual target searches, not previous comparisons")
            rows = []
            ambiguous = []
            for r in records:
                rs = [self.cat.by_id[p] for p in r["ids"]]
                if len({value(x, a.field) for x in rs}) > 1:
                    ambiguous.append(r["id"])
                rows.extend(rs)
            if not all(r["ids"] for r in records):
                return self.add(
                    "compare",
                    [],
                    None,
                    [a.field],
                    a.goal,
                    parents=a.result_ids,
                    missing_target=True,
                )
            if not ambiguous and len({r["product_id"] for r in rows}) < 2:
                raise ValueError("Comparison resolves to only one distinct product")
            s.compare_ids = list(a.result_ids)
            if ambiguous:
                s.pending = ambiguous[0]
            else:
                s.pending = ""
            return self.add(
                "compare",
                list({r["product_id"]: r for r in rows}.values()),
                None,
                [a.field, "stock_status"],
                a.goal,
                parents=a.result_ids,
                ambiguous=ambiguous,
                comparison_field=a.field,
            )
        raise ValueError("This tool is handled by the graph, not the executor")

    def search(self, a):
        s = self.session
        if self.u.operation == "new" and not self.used:
            s.pending = ""
            s.compare_ids = []
        base = a.base
        if not base and self.u.operation in {"refine", "resolve"}:
            candidate = s.pending or s.active
            if candidate:
                old = s.results[candidate].get("query")
                if old and (not a.category or norm(a.category) == norm(old["category"])):
                    base = candidate
        old = s.results[base].get("query") if base else None
        if base and not old:
            raise ValueError("base must reference a product search")
        query = a.model_dump(exclude={"tool", "base", "goal", "remove_fields"})
        if query["intent"] == "browse":
            query["fields"] = list(dict.fromkeys(["price_inr", "stock_status"] + query["fields"]))
        if not any(query[k] for k in ["category", "brand", "line", "product_id"]) and not old:
            raise ValueError(
                "Supply a product category or explicit identity; an empty search cannot establish support for an unknown type"
            )
        if old:
            inherited = [
                f
                for f in old["filters"]
                if f["field"] not in set(a.remove_fields) | {c.field for c in a.filters}
            ]
            query["filters"] = inherited + query["filters"]
            for k in ["category", "brand", "line", "product_id"]:
                if not query[k]:
                    query[k] = old[k]
            if not a.fields:
                query["fields"] = old["fields"]
        elif a.remove_fields:
            raise ValueError("Cannot remove constraints without an active search")
        for f in a.filters:
            if not quote_present(f.evidence, self.evidence):
                raise ValueError(
                    f"Filter {f.field} needs an exact source quote from original or English request"
                )
            spec = self.cat.specs.get(query["category"], {}).get(f.field)
            if spec and spec["type"] == "number" and isinstance(f.value, str):
                try:
                    f.value = float(f.value)
                except ValueError as exc:
                    raise ValueError(f"{f.field} needs a numeric value") from exc
                for raw in query["filters"]:
                    if (
                        raw["field"] == f.field
                        and raw["op"] == f.op
                        and raw["evidence"] == f.evidence
                    ):
                        raw["value"] = f.value
            if (
                spec
                and spec["type"] == "number"
                and (isinstance(f.value, bool) or not isinstance(f.value, (float, int)))
            ):
                raise ValueError(f"{f.field} needs a numeric JSON value")
            if spec and spec["type"] == "boolean" and not isinstance(f.value, bool):
                raise ValueError(f"{f.field} needs boolean true/false")
        # An explicit ID must have been supplied by the shopper or already observed.
        if a.product_id and a.product_id not in self.question:
            observed = {p for rid in self.used for p in s.results[rid]["ids"]}
            if s.pending:
                observed.update(s.results[s.pending]["ids"])
            if a.product_id not in observed:
                raise ValueError("Product ID was not supplied or discovered in this conversation")
        if self.u.operation == "resolve" and s.pending:
            pending = s.results[s.pending]
            if old and base == s.pending:
                rows, resolution = self.cat.filter(query)
                allowed = set(pending["ids"])
                rows = [r for r in rows if r["product_id"] in allowed]
            else:
                rows, resolution = self.cat.filter(query)
        else:
            rows, resolution = self.cat.filter(query)
        if query["intent"] == "browse":
            rows.sort(key=lambda r: (r["price_inr"], r["product_id"]))
        else:
            rows.sort(key=lambda r: r["product_id"])
        result = self.add("search", rows, query, query["fields"], a.goal, resolution=resolution)
        s.active = result["id"]
        if base in s.compare_ids:
            s.compare_ids = [result["id"] if rid == base else rid for rid in s.compare_ids]
        return result

    def context(self):
        s = self.session
        ids = list(
            dict.fromkeys(
                ([s.active] if s.active else [])
                + ([s.pending] if s.pending else [])
                + s.compare_ids
            )
        )
        return {
            "active_results": [self.view(s.results[rid]) for rid in ids],
            "pending_result": s.pending,
            "pending_comparison_targets": s.compare_ids,
            "requirements": s.requirements,
            "recent_questions": s.history[-3:],
        }

    def finalize(self, a):
        goals = set(range(len(self.u.goals)))
        if a.tool == "clarify":
            ids = a.result_ids or ([self.session.pending] if self.session.pending else [])
            rows = []
            for rid in ids:
                r = self.session.results[rid]
                rows.extend(self.cat.by_id[p] for p in r["ids"])
            if ids and not self.session.pending:
                r = self.session.results[ids[0]]
                self.session.pending = (r.get("ambiguous") or [r["id"]])[0]
            # Model wording is not trusted to carry facts: render an application question.
            out = empty("Please clarify the product or requirement you mean.", "clarify")
            if rows:
                out = self.render(
                    rows,
                    ["price_inr", "stock_status"],
                    "clarify",
                    "Which product or variant do you mean?",
                )
            return out
        if set(a.covered_goals) != goals:
            raise ValueError("finish must cover every goal index")
        if a.policy_sections or a.unsupported_policy:
            if not self.policy_read:
                raise ValueError(
                    "Read the complete policy before selecting support or declaring a policy gap"
                )
        if any(pid not in self.cat.policy for pid in a.policy_sections):
            raise ValueError("Unknown policy subsection ID")
        if not a.result_ids and not a.policy_sections and not a.unsupported_policy:
            raise ValueError("Finish needs tool evidence; use search even to establish no match")
        if len(set(a.result_ids)) != len(a.result_ids):
            raise ValueError("Duplicate final result IDs")
        records = [self.session.results[r] for r in a.result_ids]
        if self.session.compare_ids and not any(r["kind"] == "compare" for r in records):
            raise ValueError("The pending comparison must be completed with compare, or clarified")
        coverage = {r["goal"] for r in records} | self.policy_goals
        if not goals <= coverage:
            raise ValueError("Missing tool evidence for one or more goals")
        parts = []
        for r in records:
            rows = [self.cat.by_id[p] for p in r["ids"]]
            if not rows:
                parts.append(
                    empty("No product matches these requirements in the supplied catalogue.")
                )
                continue
            fields = r["fields"]
            unknown = [f for f in fields if any(value(row, f) is None for row in rows)]
            ambiguous = r.get("ambiguous") or (
                r.get("query")
                and r["query"]["intent"] == "lookup"
                and len(
                    {json.dumps([value(row, f) for f in fields], sort_keys=True) for row in rows}
                )
                > 1
            )
            if ambiguous:
                self.session.pending = (r.get("ambiguous") or [r["id"]])[0]
                parts.append(
                    self.render(
                        rows,
                        fields,
                        "clarify",
                        "Several variants have different requested values. Which one do you mean?",
                    )
                )
                continue
            part = self.render(
                rows,
                fields,
                "refuse" if unknown else "answer",
                "Matching options:" if (r.get("query") or {}).get("intent") == "browse" else "",
            )
            if unknown:
                part["answer_text"] += (
                    "\nThe catalogue does not specify "
                    + ", ".join(unknown)
                    + ", so I cannot confirm that information."
                )
            if r["kind"] == "compare" and not unknown:
                fld = r["comparison_field"]
                best = (min if fld == "price_inr" else max)(value(row, fld) for row in rows)
                winners = [row["product_id"] for row in rows if value(row, fld) == best]
                part["answer_text"] += (
                    "\n"
                    + ("Lowest price" if fld == "price_inr" else "Highest rating")
                    + " among these: "
                    + ", ".join("[" + p + "]" for p in winners)
                    + "."
                )
            parts.append(part)
        if a.policy_sections:
            p = empty(
                "\n\n".join(
                    self.cat.policy[pid]["text"] + f" [Policy {pid}]" for pid in a.policy_sections
                ),
                "answer",
            )
            p["cited_policy_sections"] = a.policy_sections
            parts.append(p)
        if a.unsupported_policy:
            parts.append(empty("The supplied policy does not specify that requested topic."))
        out = empty("", "answer")
        out["answer_text"] = "\n\n".join(p["answer_text"] for p in parts)
        for k in ["cited_product_ids", "cited_policy_sections", "stated_prices", "stated_facts"]:
            for p in parts:
                for item in p[k]:
                    if item not in out[k]:
                        out[k].append(item)
        out["action"] = (
            "clarify"
            if any(p["action"] == "clarify" for p in parts)
            else "refuse"
            if any(p["action"] == "refuse" for p in parts)
            else "answer"
        )
        return out

    def render(self, rows, fields, action, prefix=""):
        out = empty("", action)
        lines = [prefix] if prefix else []
        for row in rows[:5]:
            pid = row["product_id"]
            out["cited_product_ids"].append(pid)
            facts = []
            for f in fields:
                v = value(row, f)
                if v is None:
                    facts.append(f"{f}: not listed")
                    continue
                if f == "price_inr":
                    facts.append(f"₹{v:,}")
                    out["stated_prices"].append({"product_id": pid, "price_inr": v})
                else:
                    facts.append(
                        f"{f}: " + ("yes" if v is True else "no" if v is False else str(v))
                    )
                    out["stated_facts"].append({"product_id": pid, "field": f, "value": v})
            if action == "clarify":
                facts.append("variants: " + json.dumps(row["attributes"], ensure_ascii=False))
            lines.append(f"{row['title']} [{pid}] — " + "; ".join(facts) + ".")
        if len(rows) > 5:
            lines.append(f"Showing 5 of {len(rows)} matching products.")
        out["answer_text"] = "\n".join(lines)
        return out

    def verify(self, out):
        for item in out["stated_prices"]:
            if (
                item["product_id"] not in out["cited_product_ids"]
                or value(self.cat.by_id[item["product_id"]], "price_inr") != item["price_inr"]
            ):
                raise ValueError("Price integrity failed")
        for item in out["stated_facts"]:
            if (
                item["product_id"] not in out["cited_product_ids"]
                or value(self.cat.by_id[item["product_id"]], item["field"]) != item["value"]
            ):
                raise ValueError("Fact integrity failed")
        if any(pid not in self.cat.policy for pid in out["cited_policy_sections"]):
            raise ValueError("Policy citation integrity failed")


def empty(text, action="refuse"):
    return {
        "action": action,
        "answer_text": text,
        "cited_product_ids": [],
        "cited_policy_sections": [],
        "stated_prices": [],
        "stated_facts": [],
    }
