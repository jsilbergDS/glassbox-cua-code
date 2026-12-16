import pytest

from harness import actions as A
from harness.actions import Condition
from harness.env import ActionNotAvailable, RestartResult, ShellResult, execute_action


def test_harness_tools_and_arguments():
    assert A.ALL_ACTIONS == ("shell", "restart_app", "done")
    args = {n: list(A.param_schema(n)["properties"]) for n in A.ALL_ACTIONS}
    assert args == {"shell": ["cmd"], "restart_app": [], "done": ["message"]}


@pytest.mark.parametrize("cond,shell,restart", [("gui", False, False), ("gui_rw", True, True)])
def test_availability_per_condition(cond, shell, restart):
    avail = A.available_actions(cond)
    assert ("shell" in avail) is shell
    assert ("restart_app" in avail) is restart
    assert "done" in avail


def test_parse_valid():
    assert A.parse_action("restart_app", None) == A.RestartApp()
    assert A.parse_action("shell", {"cmd": "ls"}) == A.Shell("ls")
    assert A.parse_action("done", {"message": "ok"}) == A.Done("ok")


@pytest.mark.parametrize("name,args,msg", [
    ("teleport", {}, "unknown action"),
    ("shell", {}, "missing"),
    ("shell", {"cmd": "ls", "z": 3}, "unexpected"),
    ("shell", {"cmd": 5}, "string"),
    ("done", {"message": "a" * (A.MAX_TEXT_CHARS + 1)}, "longer"),
])
def test_parse_rejects(name, args, msg):
    with pytest.raises(A.ActionParseError, match=msg):
        A.parse_action(name, args)


def test_schema_is_closed():
    s = A.param_schema("shell")
    assert s["required"] == ["cmd"] and s["additionalProperties"] is False


class Env:
    def __init__(self, condition):
        self.condition = Condition(condition)
        self.events = []

    def shell(self, cmd):
        self.events.append(("shell", cmd))
        return ShellResult(cmd, 0, "out", "")

    def restart_app(self):
        self.events.append(("restart_app",))
        return RestartResult(True, "ok")


@pytest.mark.parametrize("action", [A.Shell("ls"), A.RestartApp()])
def test_execute_refuses_unavailable_actions(action):
    env = Env("gui")
    with pytest.raises(ActionNotAvailable):
        execute_action(env, action)
    assert env.events == []


def test_execute_dispatches_harness_tools():
    env = Env("gui_rw")
    assert execute_action(env, A.Shell("ls")).shell.stdout == "out"
    assert execute_action(env, A.RestartApp()).summary == "restarted"
    assert execute_action(env, A.Done("x")).summary == "done"
    assert env.events == [("shell", "ls"), ("restart_app",)]
