"""Post-episode preservation tests: the agent's change must not break the rest of the app.
Runs on the Docker host.

Preservation runs on the agent's *patched* source, after the episode, in a fresh episode:
the task snapshot with final.diff applied and the DB reset to the task's seed. The checks
live in tasks/app_checks/ (and the regression test in the task's folder) and are never visible
to the agent. Writes <episode>/preservation.json in the format eval/score.py reads.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from eval.evaldb import EvalDB
from harness.actions import Condition
from harness.docker_env import GB_DATA
from tasks.live_env import ROOT, SOLVER_IMAGE, APP_URLS, _load
from tasks.schema import APP_SUITE, TaskSpec


PRESERVE_HEALTH_TIMEOUT = "600"  # seconds; a patched frontend may rebuild on start


def _episode(app: str, episode: str, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    import os
    return subprocess.run(["bash", str(ROOT / "apps/lib/episode.sh"), app, episode, *args],
                          capture_output=True, text=True, timeout=900,
                          env={**os.environ, **(env or {})})


def run_preservation(episode_dir: str | Path, spec: TaskSpec, *,
                     gb_data: str = GB_DATA) -> dict:
    ep = Path(episode_dir)
    diff = (ep / "final.diff").read_text(errors="surrogateescape") if (ep / "final.diff").exists() else ""
    app = spec.app_name
    pid = "pr-" + hashlib.sha256(str(ep.resolve()).encode()).hexdigest()[:12]
    out: dict = {"specs": {}}
    try:
        _episode(app, pid, "destroy")
        res = _episode(app, pid, "create", Condition.GUI.value, f"{app}@{spec.id}")
        if res.returncode != 0:
            raise RuntimeError(f"could not create preservation episode: {res.stderr[-400:]}")
        if diff.strip():
            src = Path(gb_data) / "episodes" / app / pid / "src"
            patch = subprocess.run(["sudo", "patch", "-p1", "--forward", "--no-backup-if-mismatch",
                                    "-d", str(src)], input=diff.encode(errors="surrogateescape"),
                                   capture_output=True)
            if patch.returncode != 0:
                raise RuntimeError(f"final.diff does not apply: {patch.stdout.decode()[-300:]}")
        # A patched frontend rebuilds on start; allow longer than an episode's health timeout.
        up = _episode(app, pid, "up", env={"GB_HEALTH_TIMEOUT": PRESERVE_HEALTH_TIMEOUT})
        app_up = up.returncode == 0
        if not app_up:
            out["start_error"] = (up.stderr or up.stdout or "")[-1500:]
        for entry in spec.preservation:
            if entry == APP_SUITE:
                continue  # no app_suite runner yet (Leantime's image lacks dev dependencies)
            if not app_up:
                out["specs"][entry] = {"passed": False, "detail": "patched app does not start"}
                continue
            name = entry.removeprefix("tasks/")  # the runner takes a path under tasks/
            run = subprocess.run(
                ["docker", "run", "--rm", "--network", f"gb-{app}-{pid}_app_net",
                 "-v", f"{ROOT / 'tasks'}:/gb/tasks:ro", "--ipc=host", SOLVER_IMAGE,
                 "python3", "/gb/tasks/gui_runner/runner.py", "preserve", name, APP_URLS[app]],
                capture_output=True, text=True, timeout=1800)
            gui = json.loads(run.stdout.strip().splitlines()[-1])
            if not gui["completed"]:
                out["specs"][entry] = {"passed": False, "detail": f"GUI part stuck: {gui['detail']}"}
                continue
            mod = _load(ROOT / entry)
            ok, detail = (mod.db_check(EvalDB(app, f"gb-{app}-{pid}"))
                          if hasattr(mod, "db_check") else (True, ""))
            out["specs"][entry] = {"passed": bool(ok), "detail": "" if ok else detail}
        if spec.reference_regression and app_up:
            name = spec.reference_regression.removeprefix("tasks/")
            run = subprocess.run(
                ["docker", "run", "--rm", "--network", f"gb-{app}-{pid}_app_net",
                 "-v", f"{ROOT / 'tasks'}:/gb/tasks:ro", "--ipc=host", SOLVER_IMAGE,
                 "python3", "/gb/tasks/gui_runner/runner.py", "regress", name, APP_URLS[app]],
                capture_output=True, text=True, timeout=1800)
            gui = json.loads(run.stdout.strip().splitlines()[-1])
            if gui["completed"]:
                ok, detail = _load(ROOT / spec.reference_regression).db_check(EvalDB(app, f"gb-{app}-{pid}"))
            else:
                ok, detail = False, f"GUI part stuck: {gui['detail']}"
            out["reference_regression"] = {"passed": bool(ok), "detail": "" if ok else detail}
        out["passed"] = all(v["passed"] for v in out["specs"].values())
        return out
    finally:
        _episode(app, pid, "destroy")
        (ep / "preservation.json").write_text(json.dumps(out, indent=1))
