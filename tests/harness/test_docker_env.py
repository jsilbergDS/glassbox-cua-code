"""Offline checks for harness.docker_env (live checks: tests/invariants/test_live.py)."""

import pytest

from harness.actions import Condition
from harness.docker_env import DockerEnvironment, xdotool_combo


@pytest.mark.parametrize("combo, expected", [
    ("Enter", "Return"),
    ("Tab", "Tab"),
    ("ctrl+a", "ctrl+a"),
    ("shift+Tab", "shift+Tab"),
    ("Ctrl + Shift + I", "ctrl+shift+I"),
    ("Escape", "Escape"),
    ("backspace", "BackSpace"),
    ("PageDown", "Next"),
    ("F12", "F12"),
    ("cmd+l", "super+l"),
    ("BackSpace", "BackSpace"),
])
def test_key_combos_map_to_xdotool(combo, expected):
    assert xdotool_combo(combo) == expected


@pytest.mark.parametrize("bad", ["", "ctrl+", "ctrl+$(id)", "a;b"])
def test_bad_key_combos_are_rejected(bad):
    with pytest.raises(ValueError):
        xdotool_combo(bad)


def test_satisfies_environment_protocol_and_gates_actions():
    from harness.env import Environment

    env = DockerEnvironment("leantime", "unit", Condition.GUI, start=False)
    assert isinstance(env, Environment)
    with pytest.raises(RuntimeError):
        env.shell("ls")
    with pytest.raises(RuntimeError):
        env.restart_app()
