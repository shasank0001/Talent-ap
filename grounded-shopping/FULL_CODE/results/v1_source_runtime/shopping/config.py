"""Runtime settings. Model files live outside the application repository."""

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
DEFAULT_PACK = (
    PROJECT.parent
    / "phase-20261024124600-R3_Grounded_Shopping_Assistant_v1_0"
    / "R3_Grounded_Shopping_Assistant"
)


@dataclass(frozen=True)
class Settings:
    data_dir: Path = Path(os.getenv("R3_DATA_DIR", str(DEFAULT_PACK / "data")))
    base_url: str = os.getenv("R3_MODEL_URL", "http://127.0.0.1:8091/v1")
    model: str = os.getenv("R3_MODEL", "gemma4-e2b-q4_0")
    temperature: float = 0.0
    max_tokens: int = 700
    timeout_seconds: int = 60
    max_attempts: int = 2
    max_shown: int = 5
