"""Bounded local model calls with schema validation and measured token usage."""

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import TypeVar

import requests
from pydantic import BaseModel, ValidationError

from .config import Settings

LOG = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def required_schema(schema: dict) -> dict:
    """Prevent grammar-constrained models from omitting all optional extraction slots."""
    if isinstance(schema, dict):
        schema = {k: required_schema(v) for k, v in schema.items() if k != "default"}
        if schema.get("type") == "object" and "properties" in schema:
            schema["required"] = list(schema["properties"])
    elif isinstance(schema, list):
        schema = [required_schema(v) for v in schema]
    return schema


class ModelError(RuntimeError):
    pass


class LocalModel:
    def __init__(self, settings: Settings, cache_dir: Path | None = None):
        self.settings = settings
        self.cache_dir = cache_dir
        self.calls: list[dict] = []
        self.session = requests.Session()

    def structured(self, system: str, user: dict, schema: type[T]) -> T:
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(user, ensure_ascii=False)},
        ]
        body = {
            "model": self.settings.model,
            "messages": messages,
            "temperature": self.settings.temperature,
            "seed": 42,
            "max_tokens": self.settings.max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "strict": True,
                    "schema": required_schema(schema.model_json_schema()),
                },
            },
        }
        key = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        path = self.cache_dir / f"{key}.json" if self.cache_dir else None
        if path and path.exists():
            cached = json.loads(path.read_text())
            # Cached replay is never represented as live model latency/tokens.
            self.calls.append(
                {
                    "cache_hit": True,
                    "original_usage": cached["usage"],
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "latency_ms": 0,
                }
            )
            return schema.model_validate(cached["value"])
        last_error = ""
        for attempt in range(self.settings.max_attempts):
            started = time.perf_counter()
            try:
                response = self.session.post(
                    self.settings.base_url.rstrip("/") + "/chat/completions",
                    json=body,
                    timeout=(5, self.settings.timeout_seconds),
                )
                response.raise_for_status()
                payload = response.json()
                usage = payload.get("usage", {})
                call = {
                    "cache_hit": False,
                    "tokens_in": usage.get("prompt_tokens", 0),
                    "tokens_out": usage.get("completion_tokens", 0),
                    "latency_ms": round((time.perf_counter() - started) * 1000, 3),
                    "finish_reason": payload["choices"][0].get("finish_reason"),
                }
                self.calls.append(call)
                content = payload["choices"][0]["message"]["content"]
                call["raw_output"] = content
                value = schema.model_validate_json(content)
                if call["finish_reason"] == "length":
                    raise ValueError("Model output was truncated")
                if path:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(json.dumps({"value": value.model_dump(), "usage": call}))
                return value
            except (
                requests.RequestException,
                ValidationError,
                ValueError,
                KeyError,
                TypeError,
            ) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                LOG.warning("Model attempt %s failed: %s", attempt + 1, last_error[:300])
                if attempt + 1 < self.settings.max_attempts:
                    time.sleep(0.25 * (attempt + 1))
        raise ModelError(last_error)
