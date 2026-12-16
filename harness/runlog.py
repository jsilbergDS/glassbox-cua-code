"""Per-episode run logging.

runs/<run_id>/<episode_id>/
    config.json          everything needed to reproduce the episode
    trajectory.jsonl     one line per step
    screens/             PNGs, step_000.png is the initial screen
    shell.log            every shell command and restart_app with output
    restarts/            source diff at each restart_app (step_NNN.diff)
    final.diff           source diff against the snapshot
    checker.json         written by the checker after the episode (stub here)
    preservation.json    written by preservation tests after the episode (stub here)
    cost.json            token counts and cost, total and per step
"""

from __future__ import annotations

import datetime as dt
import json
import re
import secrets
from pathlib import Path
from typing import Any

EPISODE_FILES = (
    "config.json",
    "trajectory.jsonl",
    "screens",
    "shell.log",
    "final.diff",
    "checker.json",
    "preservation.json",
    "cost.json",
)

_STUB = {"status": "not_run", "note": "written by the evaluation side after the episode"}


def new_run_id() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)


def safe_id(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")


def _dump(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)


class EpisodeLogger:
    def __init__(self, runs_dir: Path | str, run_id: str, episode_id: str):
        self.dir = Path(runs_dir) / safe_id(run_id) / safe_id(episode_id)
        if self.dir.exists():
            raise FileExistsError(f"{self.dir} already exists; never overwrite a run")
        (self.dir / "screens").mkdir(parents=True)
        self._traj = open(self.dir / "trajectory.jsonl", "w", encoding="utf-8")
        self._shell = open(self.dir / "shell.log", "w", encoding="utf-8")

    def write_json(self, name: str, obj: Any) -> None:
        (self.dir / name).write_text(
            json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True, default=str) + "\n",
            encoding="utf-8",
        )

    def save_screen(self, step: int, png: bytes) -> str:
        rel = f"screens/step_{step:03d}.png"
        (self.dir / rel).write_bytes(png)
        return rel

    def log_step(self, record: dict[str, Any]) -> None:
        self._traj.write(_dump(record) + "\n")
        self._traj.flush()

    def save_restart_diff(self, step: int, diff: str) -> str:
        """Source diff at a restart_app call (restarts/step_NNN.diff): a change the agent
        reverts before the end leaves final.diff empty but shows up here."""
        (self.dir / "restarts").mkdir(exist_ok=True)
        rel = f"restarts/step_{step:03d}.diff"
        (self.dir / rel).write_text(diff, encoding="utf-8")
        return rel

    def log_shell(self, step: int, header: str, output: str, status: str) -> None:
        self._shell.write(f"### step {step}\n{header}\n{output}")
        if output and not output.endswith("\n"):
            self._shell.write("\n")
        self._shell.write(f"[{status}]\n\n")
        self._shell.flush()

    def finalize(self, *, final_diff: str, cost: dict[str, Any]) -> None:
        (self.dir / "final.diff").write_text(final_diff, encoding="utf-8")
        self.write_json("cost.json", cost)
        for name in ("checker.json", "preservation.json"):
            if not (self.dir / name).exists():
                self.write_json(name, _STUB)
        self.close()

    def close(self) -> None:
        for f in (self._traj, self._shell):
            if not f.closed:
                f.close()
