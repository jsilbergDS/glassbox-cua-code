"""Docker-backed Environment for one episode.

The workspace is two containers per episode: `browser` (Chromium under Xvfb, on
app_net only) and, for gui_rw, `shell` (network_mode: none, source at /src).
Everything is driven from the host with `docker exec`; nothing in the workspace listens
on a port. restart_app and episode setup go through apps/lib/episode.sh on the host.
Runs on the Docker host where the episode directories live: $GB_DATA (default
/srv/glassbox, the same default as apps/lib/episode.sh).
"""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

from harness.actions import Condition
from harness.env import RestartResult, ShellResult

ROOT = Path(__file__).resolve().parents[1]
GB_DATA = os.environ.get("GB_DATA", "/srv/glassbox")  # snapshots/ and episodes/ live here
SHELL_TIMEOUT_S = 120
MAX_SHELL_OUTPUT = 100_000  # bytes per stream; the loop truncates further for the model
MAX_WAIT_S = 30
UTF8_ENV = ["-e", "LANG=C.UTF-8", "-e", "LC_ALL=C.UTF-8"]

# Key names the tool description promises ("Enter", "Tab", "ctrl+a", "shift+Tab"),
# plus common aliases, mapped to xdotool keysyms.
_KEYS = {
    "enter": "Return", "return": "Return", "tab": "Tab", "esc": "Escape",
    "escape": "Escape", "backspace": "BackSpace", "delete": "Delete", "del": "Delete",
    "space": "space", "up": "Up", "down": "Down", "left": "Left", "right": "Right",
    "arrowup": "Up", "arrowdown": "Down", "arrowleft": "Left", "arrowright": "Right",
    "pageup": "Prior", "pagedown": "Next", "home": "Home", "end": "End",
    "insert": "Insert", "ctrl": "ctrl", "control": "ctrl", "alt": "alt",
    "shift": "shift", "cmd": "super", "meta": "super", "super": "super", "win": "super",
}


def xdotool_combo(combo: str) -> str:
    if combo.strip() == "+":
        return "plus"
    parts = [p.strip() for p in re.split(r"\s*\+\s*", combo.strip())]
    if not combo.strip() or any(not p for p in parts):
        raise ValueError(f"bad key combo: {combo!r}")
    out = []
    for p in parts:
        low = p.lower()
        if low in _KEYS:
            out.append(_KEYS[low])
        elif re.fullmatch(r"f([1-9]|1[0-2])", low):
            out.append(low.upper())
        elif p == "-":  # xdotool reads a bare "-" as an option and exits 2 ("ctrl+-", zoom out)
            out.append("minus")
        elif len(p) == 1:
            out.append(p)
        elif re.fullmatch(r"[A-Za-z_]+", p):  # already a keysym, e.g. "BackSpace"
            out.append(p)
        else:
            raise ValueError(f"unknown key: {p!r}")
    return "+".join(out)


ARTIFACT_RE = re.compile(r"(^|/)__pycache__/|\.py[co]$")


def drop_artifacts(diff: str) -> str:
    """Remove per-file sections of a git diff whose path is a build artifact."""
    parts = re.split(r"(?m)^(?=diff --git )", diff)
    keep = []
    for part in parts:
        m = re.match(r"diff --git a/(\S+) b/(\S+)", part)
        if m and (ARTIFACT_RE.search(m[1]) or ARTIFACT_RE.search(m[2])):
            continue
        keep.append(part)
    return "".join(keep)


class DockerEnvironment:
    width = 1280
    height = 800

    def __init__(self, app: str, episode: str, condition: Condition | str, *,
                 gb_data: str | os.PathLike = GB_DATA, start: bool = True,
                 snapshot: str | None = None):
        self.app = app
        self.episode = episode
        self.condition = Condition(condition)
        self.gb_data = Path(gb_data)
        self.project = f"gb-{app}-{episode}"
        self.browser = f"{self.project}-browser-1"
        self.shell_container = f"{self.project}-shell-1"
        self.episode_dir = self.gb_data / "episodes" / app / episode
        # <app> (base) or <app>@<task>: the task's seeded DB and blocked source, which is
        # also the baseline final_diff compares against.
        self.snapshot = snapshot or app
        self.snapshot_src = self.gb_data / "snapshots" / self.snapshot / "src"
        if start:
            self._episode("create", self.condition.value, self.snapshot)
            self._episode("up")

    # ---- plumbing
    def _episode(self, *args: str, check: bool = True, timeout: int = 300) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["bash", str(ROOT / "apps/lib/episode.sh"), self.app, self.episode, *args],
            capture_output=True, text=True, check=check, timeout=timeout)

    def _xdo(self, *args: str, timeout: float = 30) -> None:
        # A UTF-8 locale, or `xdotool type` rejects anything outside ASCII ("£", "é"):
        # "Invalid multi-byte sequence encountered".
        subprocess.run(["docker", "exec", *UTF8_ENV, self.browser, "xdotool", *args],
                       check=True, capture_output=True, timeout=timeout)

    # ---- screen, mouse and keyboard (the providers' computer-use actions)
    def screenshot(self) -> bytes:
        res = subprocess.run(["docker", "exec", self.browser, "import", "-window", "root",
                              "png:-"], check=True, capture_output=True, timeout=30)
        return res.stdout

    @staticmethod
    def _move(x: int, y: int) -> list[str]:
        """Move the pointer, then let the page see it. Not `mousemove --sync`: when the pointer is
        already there it waits ~15 s for a motion event that never comes (0.1 s for a new
        position, 15.3 s for a repeat), which an agent scrolling at one spot would pay on nearly
        every scroll."""
        return ["mousemove", str(x), str(y), "sleep", "0.05"]

    def drag(self, x1: int, y1: int, x2: int, y2: int) -> None:
        # Intermediate moves so pages that track mousemove see a real drag.
        # No --sync: `mousemove --sync` to where the pointer already is never returns, and a
        # short drag rounds several steps to the same pixel. Repeated points are dropped;
        # short sleeps let the page see each move.
        steps = 8
        pts = [(round(x1 + (x2 - x1) * i / steps), round(y1 + (y2 - y1) * i / steps))
               for i in range(1, steps + 1)]
        pts = [p for k, p in enumerate(pts) if p != ((x1, y1) if k == 0 else pts[k - 1])]
        args = ["mousemove", str(x1), str(y1), "sleep", "0.05", "mousedown", "1"]
        for x, y in pts:
            args += ["sleep", "0.03", "mousemove", str(x), str(y)]
        args += ["sleep", "0.03", "mouseup", "1"]
        self._xdo(*args)

    def type(self, text: str) -> None:
        self._xdo("type", "--delay", "8", "--", text)

    def wait(self, seconds: float) -> None:
        time.sleep(max(0.0, min(float(seconds), MAX_WAIT_S)))

    def _with_modifiers(self, modifiers: str | None, args: list[str]) -> list[str]:
        if not modifiers:
            return args
        mods = xdotool_combo(modifiers)
        return ["keydown", mods, *args, "keyup", mods]

    def mouse_click(self, x: int | None, y: int | None, *, button: int = 1, repeat: int = 1,
                    modifiers: str | None = None) -> None:
        move = self._move(x, y) if x is not None else []
        click = ["click", "--repeat", str(repeat), "--delay", "80", str(button)]
        self._xdo(*move, *self._with_modifiers(modifiers, click))

    def mouse_move(self, x: int, y: int) -> None:
        self._xdo(*self._move(x, y))

    def mouse_down(self) -> None:
        self._xdo("mousedown", "1")

    def mouse_up(self) -> None:
        self._xdo("mouseup", "1")

    def cursor_position(self) -> tuple[int, int]:
        out = subprocess.run(["docker", "exec", self.browser, "xdotool", "getmouselocation",
                              "--shell"], check=True, capture_output=True, text=True,
                             timeout=30).stdout
        vals = dict(line.split("=", 1) for line in out.split() if "=" in line)
        return int(vals["X"]), int(vals["Y"])

    def drag_with_modifiers(self, x1: int, y1: int, x2: int, y2: int,
                            modifiers: str | None) -> None:
        if not modifiers:
            return self.drag(x1, y1, x2, y2)
        mods = xdotool_combo(modifiers)
        self._xdo("keydown", mods)
        try:
            self.drag(x1, y1, x2, y2)
        finally:
            self._xdo("keyup", mods)

    def scroll_direction(self, x: int | None, y: int | None, direction: str, amount: int,
                         modifiers: str | None = None) -> None:
        button = {"up": "4", "down": "5", "left": "6", "right": "7"}[direction]
        move = self._move(x, y) if x is not None else []
        click = ["click", "--repeat", str(max(1, amount)), "--delay", "30", button]
        # OpenAI's scroll is in pixels and a model may ask for 100000 to reach the end (1000 clicks,
        # 30 s), past a fixed 30 s timeout. Allow time for every click.
        self._xdo(*move, *self._with_modifiers(modifiers, click), timeout=30 + 0.05 * max(1, amount))

    def key_repeat(self, combo: str, repeat: int = 1) -> None:
        self._xdo("key", "--clearmodifiers", "--repeat", str(max(1, min(repeat, 100))),
                  "--delay", "40", xdotool_combo(combo))

    def hold_key(self, combo: str, seconds: float) -> None:
        keys = xdotool_combo(combo)
        self._xdo("keydown", keys, "sleep", str(max(0.0, min(float(seconds), MAX_WAIT_S))),
                  "keyup", keys)

    def zoom(self, x0: int, y0: int, x1: int, y1: int) -> bytes:
        """The region at full resolution, as PNG (coordinates stay full-screen)."""
        x0, x1 = sorted((max(0, x0), min(self.width, x1)))
        y0, y1 = sorted((max(0, y0), min(self.height, y1)))
        if x1 - x0 < 1 or y1 - y0 < 1:
            raise ValueError("empty zoom region")
        res = subprocess.run(["docker", "exec", self.browser, "import", "-window", "root",
                              "-crop", f"{x1 - x0}x{y1 - y0}+{x0}+{y0}", "+repage", "png:-"],
                             check=True, capture_output=True, timeout=30)
        return res.stdout

    # ---- source access
    def shell(self, cmd: str) -> ShellResult:
        if self.condition is not Condition.GUI_RW:
            raise RuntimeError("shell is only available in gui_rw")
        t0 = time.monotonic()
        # timeout runs inside the container, so a hung command is killed there too.
        res = subprocess.run(
            ["docker", "exec", "-u", "agent", "-w", "/src", self.shell_container,
             "timeout", "-k", "2", str(SHELL_TIMEOUT_S), "bash", "-lc", cmd],
            capture_output=True, timeout=SHELL_TIMEOUT_S + 15)
        out = res.stdout[:MAX_SHELL_OUTPUT].decode(errors="replace")
        err = res.stderr[:MAX_SHELL_OUTPUT].decode(errors="replace")
        return ShellResult(cmd=cmd, exit_code=res.returncode, stdout=out, stderr=err,
                           duration_s=time.monotonic() - t0,
                           timed_out=res.returncode in (124, 137))

    def restart_app(self) -> RestartResult:
        if self.condition is not Condition.GUI_RW:
            raise RuntimeError("restart_app is only available in gui_rw")
        t0 = time.monotonic()
        # Apps with long builds can need more than the default 300 s; GB_RESTART_TIMEOUT (seconds)
        # raises the limit.
        res = self._episode("restart", check=False, timeout=int(os.environ.get("GB_RESTART_TIMEOUT", "300")))
        return RestartResult(ok=res.returncode == 0,
                             output=(res.stdout + res.stderr).strip()[-4000:],
                             duration_s=time.monotonic() - t0)

    def final_diff(self) -> str:
        """Unified diff of the episode source against the snapshot, with a/ b/ paths.
        Build artifacts the app writes at run time (Python bytecode) are left out: they
        aren't the agent's change, and binary hunks can't be replayed (eval/preserve.py)."""
        src = self.episode_dir / "src"
        res = subprocess.run(
            ["git", "diff", "--no-index", "--no-color", "--binary", "--no-ext-diff",
             str(self.snapshot_src), str(src)],
            capture_output=True, text=True, errors="replace")
        if res.returncode not in (0, 1):
            raise RuntimeError(f"diff failed: {res.stderr.strip()}")
        out = res.stdout
        for base, prefix in ((str(self.snapshot_src).lstrip("/"), "a"),
                             (str(src).lstrip("/"), "b")):
            out = out.replace(f"{prefix}/{base}/", f"{prefix}/")
            # Headers of added/deleted files name the other side too.
            out = out.replace(f"a/{base}/", "a/").replace(f"b/{base}/", "b/")
        return drop_artifacts(out)

    # ---- bookkeeping
    def metadata(self) -> dict[str, Any]:
        names = ["app", "db", "browser"] + (["shell"] if self.condition is not Condition.GUI
                                            else [])
        images = {}
        for n in names:
            res = subprocess.run(
                ["docker", "inspect", "--format", "{{.Config.Image}}@{{.Image}}",
                 f"{self.project}-{n}-1"], capture_output=True, text=True)
            images[n] = res.stdout.strip() or None
        return {
            "app": self.app,
            "episode": self.episode,
            "condition": self.condition.value,
            "compose_project": self.project,
            "resolution": [self.width, self.height],
            "images": images,
            "snapshot": self.snapshot,
            "snapshot_manifest": str(self.gb_data / "snapshots" / self.snapshot / "manifest.json"),
        }

    def close(self, keep: bool = False) -> None:
        self._episode("down" if keep else "destroy", check=False)
