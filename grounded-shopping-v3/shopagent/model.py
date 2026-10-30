"""Local JSON-schema inference with bounded transport retry and usage logging."""

import copy
import json
import time
import uuid
from datetime import datetime, timezone

import requests
from pydantic import BaseModel


def inline_schema(schema):
    definitions = schema.get("$defs", {})

    def expand(obj):
        if isinstance(obj, list):
            return [expand(v) for v in obj]
        if not isinstance(obj, dict):
            return obj
        if "$ref" in obj:
            return expand(definitions[obj["$ref"].rsplit("/", 1)[-1]])
        return {k: expand(v) for k, v in obj.items() if k != "$defs"}

    return expand(schema)


def required_objects(obj):
    if isinstance(obj, list):
        return [required_objects(v) for v in obj]
    if not isinstance(obj, dict):
        return obj
    obj = {k: required_objects(v) for k, v in obj.items() if k != "default"}
    if obj.get("type") == "object" and "properties" in obj:
        obj["required"] = list(obj["properties"])
    return obj


class ModelError(RuntimeError):
    pass


class Model:
    def __init__(self, name, url, max_tokens=900):
        self.name, self.url, self.max_tokens = name, url, max_tokens
        self.calls = []
        self.session = requests.Session()

    def structured(self, system, payload, schema: type[BaseModel], stage="agent"):
        output_schema = required_objects(schema.model_json_schema())
        if stage == "review":
            task_ids = [t["id"] for t in payload.get("proposed_task_contract", [])]
            if task_ids:
                verdict = output_schema["$defs"]["TaskVerdict"]
                verdict["properties"]["task_id"]["enum"] = task_ids
                output_schema["properties"]["tasks"]["minItems"] = len(task_ids)
                output_schema["properties"]["tasks"]["maxItems"] = len(task_ids)
                evidence_ids = [r["id"] for r in payload.get("effective_results", [])]
                evidence_ids += ["policy:" + p for p in payload.get("selected_policy", {})]
                if payload.get("unsupported_policy"):
                    evidence_ids += ["policy:gap"]
                if evidence_ids:
                    verdict["properties"]["evidence_ids"]["items"]["enum"] = evidence_ids
        body = {
            "model": self.name,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "temperature": 0.1 if "lfm" in self.name else 0,
            "top_k": 50,
            "repeat_penalty": 1.1,
            "seed": 42,
            "max_tokens": self.max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "strict": True,
                    "schema": output_schema,
                },
            },
        }
        for attempt in range(2):
            start = time.perf_counter()
            call = {
                "model": self.name,
                "stage": stage,
                "attempt": attempt + 1,
                "tokens_in": 0,
                "tokens_out": 0,
                "event_id": uuid.uuid4().hex,
                "utc": datetime.now(timezone.utc).isoformat(),
                "request": copy.deepcopy(body),
            }
            try:
                r = self.session.post(
                    self.url.rstrip("/") + "/chat/completions", json=body, timeout=(5, 90)
                )
                r.raise_for_status()
                data = r.json()
                call["response"] = data
                choice = data["choices"][0]
                content = choice["message"]["content"]
                call.update(
                    raw_output=content,
                    finish_reason=choice.get("finish_reason"),
                    tokens_in=data.get("usage", {}).get("prompt_tokens", 0),
                    tokens_out=data.get("usage", {}).get("completion_tokens", 0),
                )
                if choice.get("finish_reason") == "length":
                    raise ValueError("Truncated model output")
                result = schema.model_validate_json(content)
                return result
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                call["error"] = f"{type(exc).__name__}: {str(exc)[:350]}"
                body["messages"] = body["messages"] + [
                    {
                        "role": "user",
                        "content": "Your last response failed validation: "
                        + str(exc)[:1000]
                        + ". Return a valid schema response.",
                    }
                ]
                if attempt:
                    raise ModelError(call["error"]) from exc
            finally:
                call["latency_ms"] = round((time.perf_counter() - start) * 1000, 3)
                self.calls.append(call)
        raise ModelError("No valid response")

    def choose(self, messages, actions, context=None):
        """Use native function schemas and chat templates, not a union JSON grammar."""
        from .schema import Decision

        definitions = []
        descriptions = {
            "schema": "Inspect exact attribute names, types and categorical values. Use supplied relevant_schemas first.",
            "discover": "Find possible catalogue brand/model names for misspellings. Candidates do not prove a unique SKU.",
            "search": "Filter the ENTIRE catalogue. Include every requirement as a filter with English evidence; preserve numeric relations. brand/line are explicitly named identities only. fields lists facts asked ABOUT a product, not filters. Shipping/returns are policy. browse for options/existence; lookup for named-item facts. base refines an existing result and retains unchanged filters. goal is zero-based. No matches is valid evidence.",
            "details": "Read requested facts from ALL products in a result set. Missing attributes are unknown, not false.",
            "rank": "Compute min/max over the COMPLETE result set. asc=lowest, desc=highest.",
            "compare": "Compare at least TWO independent target search results. Preserve all targets during clarification.",
            "policy": "Read COMPLETE policy with subsection IDs/headings before selecting support. A negative rule is still support.",
            "finish": "Finish using tool result IDs and actual policy subsection IDs. Cover every goal. Include comparison/rank result rather than raw inputs. No prose facts. Empty searches establish no match. unsupported_policy only if full policy has no support.",
            "clarify": "Ask shopper to resolve genuine ambiguity using candidate result IDs. Multiple browse options alone are not ambiguity.",
        }
        classes = {}
        context = context or {}
        for cls in actions:
            schema = inline_schema(cls.model_json_schema())
            props = schema["properties"]
            if "filters" in props and context.get("fields"):
                props["filters"]["items"]["properties"]["field"]["enum"] = context["fields"]
            if "result_id" in props and context.get("result_ids"):
                props["result_id"]["enum"] = context["result_ids"]
            if "base" in props:
                props["base"]["enum"] = [""] + context.get("result_ids", [])
            if "result_ids" in props and context.get("result_ids"):
                props["result_ids"]["items"]["enum"] = context["result_ids"]
            if "policy_sections" in props:
                if context.get("policy_sections"):
                    props["policy_sections"]["items"]["enum"] = context["policy_sections"]
                else:
                    props["policy_sections"]["maxItems"] = 0
            internal_name = schema["properties"]["tool"]["const"]
            name = "final_answer" if internal_name == "finish" else internal_name
            classes[name] = (cls, internal_name)
            schema["properties"].pop("tool")
            schema["required"] = [k for k in schema.get("required", []) if k != "tool"]
            schema.pop("title", None)
            definitions.append(
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": descriptions[internal_name],
                        "parameters": schema,
                    },
                }
            )
        body = {
            "model": self.name,
            "messages": messages,
            "tools": definitions,
            "tool_choice": "required",
            "parallel_tool_calls": False,
            "temperature": 0.1 if "lfm" in self.name else 0,
            "top_k": 50,
            "repeat_penalty": 1.1,
            "seed": 42,
            "max_tokens": self.max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        for attempt in range(2):
            start = time.perf_counter()
            call = {
                "model": self.name,
                "stage": "decide",
                "attempt": attempt + 1,
                "protocol": "native_tools",
                "tokens_in": 0,
                "tokens_out": 0,
                "event_id": uuid.uuid4().hex,
                "utc": datetime.now(timezone.utc).isoformat(),
                "request": copy.deepcopy(body),
            }
            try:
                r = self.session.post(
                    self.url.rstrip("/") + "/chat/completions", json=body, timeout=(5, 90)
                )
                r.raise_for_status()
                data = r.json()
                call["response"] = data
                choice = data["choices"][0]
                msg = choice["message"]
                call.update(
                    raw_output=msg,
                    finish_reason=choice.get("finish_reason"),
                    tokens_in=data.get("usage", {}).get("prompt_tokens", 0),
                    tokens_out=data.get("usage", {}).get("completion_tokens", 0),
                )
                if choice.get("finish_reason") == "length":
                    raise ValueError("Truncated native tool call")
                calls = msg.get("tool_calls", [])
                if len(calls) != 1:
                    raise ValueError("Exactly one native function call required")
                parsed = []
                for item in calls:
                    f = item["function"]
                    args = f["arguments"]
                    args = json.loads(args) if isinstance(args, str) else args
                    cls, internal = classes[f["name"]]
                    parsed.append(cls.model_validate({"tool": internal, **args}))
                return Decision(actions=parsed), msg
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                call["error"] = f"{type(exc).__name__}: {str(exc)[:350]}"
                body["messages"] = body["messages"] + [
                    {
                        "role": "user",
                        "content": "Your last tool call failed schema validation: "
                        + str(exc)[:1000]
                        + ". Correct the arguments using the function schema.",
                    }
                ]
                if attempt:
                    raise ModelError(call["error"]) from exc
            finally:
                call["latency_ms"] = round((time.perf_counter() - start) * 1000, 3)
                self.calls.append(call)
        raise ModelError("No native tool decision")
