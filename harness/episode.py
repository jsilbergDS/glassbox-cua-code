"""Episode settings shared by the native computer-use loops (harness/native_loop.py for Claude,
harness/native_openai_loop.py for OpenAI)."""

from __future__ import annotations

import random
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness import prompts
from harness.actions import Condition
from harness.model_io import Usage

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class EpisodeConfig:
    task_id: str
    task_prompt: str
    condition: Condition
    category: str = ""  # task category, recorded for scoring (eval/score.py)
    variant: str = "neutral"
    app_id: str = ""
    step_budget: int = 50
    shell_output_chars: int = 4000  # per shell / restart_app result returned to the model, tail kept
    max_cost_usd: float | None = None
    seed: int | None = None
    repeat: int = 0

    def __post_init__(self) -> None:
        self.condition = Condition(self.condition)
        if self.variant not in prompts.valid_variants(self.condition):
            raise ValueError(f"variant {self.variant!r} not valid for {self.condition.value}")
        if self.step_budget < 1:
            raise ValueError("step_budget must be >= 1")


@dataclass
class RetryPolicy:
    max_retries: int = 6
    base_delay_s: float = 2.0
    max_delay_s: float = 60.0

    def delay(self, attempt: int, rng: random.Random) -> float:
        d = min(self.max_delay_s, self.base_delay_s * (2 ** attempt))
        return d * (0.5 + rng.random() / 2)  # jitter in [d/2, d]


@dataclass
class EpisodeResult:
    run_id: str
    episode_id: str
    dir: Path
    status: str  # done | budget_exhausted | cost_cap | model_error | env_error
    steps: int
    final_message: str | None
    cost_usd: float
    usage: Usage
    error: str | None = None


def _git_info() -> dict[str, Any]:
    def run(*args: str) -> str:
        try:
            return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True,
                                  text=True, timeout=10).stdout.strip()
        except Exception:
            return ""
    return {"commit": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}
