"""Runtime settings, overridable by environment variables. Model files live outside the repo."""

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
DEFAULT_PACK = (
    PROJECT.parent
    / "phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0"
    / "R3_Grounded_Shopping_Assistant"
)


def env(name: str, default: str) -> str:
    return os.getenv(name, default)


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(
        default_factory=lambda: Path(env("R3_DATA_DIR", str(DEFAULT_PACK / "data")))
    )
    # Any OpenAI-compatible local server: mlx_vlm.server (default) or llama.cpp.
    base_url: str = field(default_factory=lambda: env("R3_MODEL_URL", "http://127.0.0.1:8081/v1"))
    # mlx_vlm.server loads the model named in each request, so this must be the served path.
    model: str = field(default_factory=lambda: env("R3_MODEL", env("R3_MLX_MODEL_DIR", "")))
    temperature: float = field(default_factory=lambda: float(env("R3_TEMPERATURE", "0")))
    max_tokens: int = field(default_factory=lambda: int(env("R3_MAX_TOKENS", "700")))
    timeout_seconds: int = field(default_factory=lambda: int(env("R3_TIMEOUT_SECONDS", "60")))
    max_attempts: int = field(default_factory=lambda: int(env("R3_MAX_ATTEMPTS", "2")))
    max_shown: int = field(default_factory=lambda: int(env("R3_MAX_SHOWN", "5")))
    # Keep V2.3 as the default until the conflict/retry experiment is selected.
    normalization_mode: str = field(default_factory=lambda: env("R3_NORMALIZATION_MODE", "rewrite"))
    # After an unresolved conflict: "rewrite" answers as V2.3; "model" keeps a plan the model
    # repeated on its retry.
    conflict_fallback: str = field(default_factory=lambda: env("R3_CONFLICT_FALLBACK", "rewrite"))
