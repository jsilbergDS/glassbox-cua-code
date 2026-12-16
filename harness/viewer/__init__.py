"""Static HTML trajectory viewer.

    uv run python -m harness.viewer runs/<run_id>               # every episode + index
    uv run python -m harness.viewer runs/<run_id>/<episode_id>  # one episode
    ... --embed   inline screenshots as data URIs (single portable file)

Pages are written to runs/<run_id>/viewer/ so episode directories keep exactly
the files listed in harness/runlog.py. Without --embed, screenshots are referenced
relatively, so keep the viewer/ folder next to the episode folders.
"""

from __future__ import annotations

import base64
import html
import json
import os
from pathlib import Path
from typing import Any

TEMPLATE = Path(__file__).parent / "template.html"


def _read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def load_episode(ep_dir: Path, *, embed: bool = False, img_prefix: str = "") -> dict[str, Any]:
    steps = []
    traj = ep_dir / "trajectory.jsonl"
    for line in traj.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            # Raw provider payloads can be large; the viewer shows the parsed fields.
            rec.get("response", {}).pop("raw", None)
            steps.append(rec)

    def img(rel: str | None) -> str | None:
        if not rel:
            return None
        if embed:
            data = (ep_dir / rel).read_bytes()
            return "data:image/png;base64," + base64.b64encode(data).decode("ascii")
        return img_prefix + rel

    initial = ep_dir / "screens" / "step_000.png"
    for rec in steps:
        rec["screenshot_src"] = img(rec.get("screenshot"))
    return {
        "config": _read_json(ep_dir / "config.json", {}),
        "cost": _read_json(ep_dir / "cost.json", {}),
        "checker": _read_json(ep_dir / "checker.json", {}),
        "preservation": _read_json(ep_dir / "preservation.json", {}),
        "final_diff": (ep_dir / "final.diff").read_text(encoding="utf-8")
        if (ep_dir / "final.diff").exists() else "",
        "initial_src": img("screens/step_000.png") if initial.exists() else None,
        "steps": steps,
    }


def _page(title: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (TEMPLATE.read_text(encoding="utf-8")
            .replace("__TITLE__", html.escape(title))
            .replace("__DATA__", payload))


def render_episode(ep_dir: Path | str, out: Path | str | None = None, *, embed: bool = False) -> Path:
    ep_dir = Path(ep_dir)
    out = Path(out) if out else ep_dir.parent / "viewer" / f"{ep_dir.name}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    prefix = "" if embed else Path(os.path.relpath(ep_dir, out.parent)).as_posix() + "/"
    data = load_episode(ep_dir, embed=embed, img_prefix=prefix)
    data["mode"] = "episode"
    out.write_text(_page(ep_dir.name, data), encoding="utf-8")
    return out


def render_run(run_dir: Path | str, *, embed: bool = False) -> Path:
    run_dir = Path(run_dir)
    episodes = sorted(p for p in run_dir.iterdir() if (p / "trajectory.jsonl").exists())
    rows = []
    for ep in episodes:
        page = render_episode(ep, embed=embed)
        cfg = _read_json(ep / "config.json", {})
        cost = _read_json(ep / "cost.json", {})
        rows.append({
            "episode_id": ep.name,
            "href": page.name,
            "task": cfg.get("task", {}).get("id"),
            "condition": cfg.get("episode", {}).get("condition"),
            "variant": cfg.get("episode", {}).get("variant"),
            "model": cfg.get("model", {}).get("model"),
            "status": cost.get("episode", {}).get("status"),
            "steps": cost.get("episode", {}).get("steps"),
            "cost_usd": cost.get("total_cost_usd"),
        })
    index = run_dir / "viewer" / "index.html"
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(_page(f"Run {run_dir.name}", {"mode": "index", "run_id": run_dir.name,
                                                    "episodes": rows}), encoding="utf-8")
    return index
