"""Environment protocol the native loops drive, and the dispatcher for the harness's own tools.

The real implementation is harness.docker_env.DockerEnvironment (the per-episode Docker
workspace). The loops never talk to Docker, the browser or the DB directly, only to this
interface.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from harness import actions as A
from harness.actions import Condition


@dataclass
class ShellResult:
    cmd: str
    exit_code: int
    stdout: str
    stderr: str
    duration_s: float = 0.0
    timed_out: bool = False

    @property
    def output(self) -> str:
        if self.stderr and self.stdout:
            return f"{self.stdout}\n[stderr]\n{self.stderr}"
        return self.stdout or self.stderr


@dataclass
class RestartResult:
    ok: bool
    output: str  # build/health-check output; the error text on failure
    duration_s: float = 0.0


@dataclass
class ActionOutcome:
    """What executing one harness tool produced, as seen by the loop."""

    ok: bool
    summary: str  # one line for the log
    shell: ShellResult | None = None
    restart: RestartResult | None = None
    error: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class Environment(Protocol):
    """One episode's agent workspace. Coordinates are in screen pixels."""

    condition: Condition
    width: int
    height: int

    def screenshot(self) -> bytes:
        """PNG bytes of the current screen at width x height."""
        ...

    def zoom(self, x0: int, y0: int, x1: int, y1: int) -> bytes: ...
    def mouse_click(self, x: int | None, y: int | None, *, button: int = 1, repeat: int = 1,
                    modifiers: str | None = None) -> None: ...
    def mouse_move(self, x: int, y: int) -> None: ...
    def mouse_down(self) -> None: ...
    def mouse_up(self) -> None: ...
    def cursor_position(self) -> tuple[int, int]: ...
    def drag_with_modifiers(self, x1: int, y1: int, x2: int, y2: int,
                            modifiers: str | None) -> None: ...
    def scroll_direction(self, x: int | None, y: int | None, direction: str, amount: int,
                         modifiers: str | None = None) -> None: ...
    def type(self, text: str) -> None: ...
    def key_repeat(self, combo: str, repeat: int = 1) -> None: ...
    def hold_key(self, combo: str, seconds: float) -> None: ...
    def wait(self, seconds: float) -> None: ...

    def shell(self, cmd: str) -> ShellResult:
        """Run cmd as the unprivileged workspace user. gui_rw only."""
        ...

    def restart_app(self) -> RestartResult:
        """Rebuild and restart the app; run by the harness on the host. gui_rw only."""
        ...

    def final_diff(self) -> str:
        """Unified diff of the source tree against the snapshot ('' if none)."""
        ...

    def metadata(self) -> dict[str, Any]:
        """Image digests, seeds, URLs etc. recorded in config.json."""
        ...

    def close(self) -> None: ...


class ActionNotAvailable(RuntimeError):
    pass


def execute_action(env: Environment, action: A.Action) -> ActionOutcome:
    """Dispatch one of the harness's tools (shell, restart_app, done) to the environment.

    Availability is checked here as well as in the tool list, so a tool the
    condition does not allow can never reach the workspace.
    """
    if not A.is_available(action.NAME, env.condition):
        raise ActionNotAvailable(f"{action.NAME} is not available in condition {env.condition.value}")

    match action:
        case A.Shell(cmd=cmd):
            res = env.shell(cmd)
            status = "timed out" if res.timed_out else f"exit {res.exit_code}"
            return ActionOutcome(res.exit_code == 0 and not res.timed_out, status, shell=res)
        case A.RestartApp():
            res = env.restart_app()
            return ActionOutcome(res.ok, "restarted" if res.ok else "restart failed", restart=res)
        case A.Done():
            return ActionOutcome(True, "done")
        case _:  # pragma: no cover - exhaustive above
            raise TypeError(f"unhandled action {action!r}")
