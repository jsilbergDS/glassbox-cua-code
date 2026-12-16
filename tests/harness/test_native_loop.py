"""Offline tests for the native computer-use loop (fake API client, fake environment)."""

import copy
from types import SimpleNamespace as NS


from harness.actions import Condition
from harness.env import RestartResult, ShellResult
from harness.episode import EpisodeConfig, RetryPolicy
from harness.native_loop import NOT_EXECUTED, run_native_episode

PNG = b"\x89PNG\r\n\x1a\nfake"


class FakeEnv:
    width, height = 1280, 800

    def __init__(self, condition):
        self.condition = Condition(condition)
        self.calls = []

    def screenshot(self):
        return PNG

    def zoom(self, *r):
        self.calls.append(("zoom", r))
        return PNG

    def mouse_click(self, x, y, *, button=1, repeat=1, modifiers=None):
        if x is not None and x < 0:
            raise ValueError("off screen")
        self.calls.append(("click", x, y, button, repeat, modifiers))

    def type(self, text):
        self.calls.append(("type", text))

    def key_repeat(self, combo, repeat=1):
        self.calls.append(("key", combo, repeat))

    def scroll_direction(self, x, y, d, n, mods=None):
        self.calls.append(("scroll", x, y, d, n))

    def wait(self, s):
        self.calls.append(("wait", s))

    def shell(self, cmd):
        self.calls.append(("shell", cmd))
        return ShellResult(cmd=cmd, exit_code=0, stdout="x" * 9000, stderr="")

    def restart_app(self):
        return RestartResult(ok=True, output="")

    def final_diff(self):
        return ""

    def metadata(self):
        return {"fake": True}


def tool_use(i, name, inp, computer=True):
    d = {"type": "tool_use", "id": f"tu{i}", "name": name, "input": inp}
    if computer:
        d["toolset_name"] = "computer"
    return d


class Resp:
    def __init__(self, blocks, stop="tool_use"):
        self._blocks = blocks
        self.content = [NS(**b) for b in blocks]
        self.stop_reason = stop
        self.model = "claude-opus-5-5"
        self.usage = NS(input_tokens=1000, output_tokens=100,
                        cache_read_input_tokens=0, cache_creation_input_tokens=0)

    def to_dict(self):
        return {"content": copy.deepcopy(self._blocks)}

    def model_dump(self, mode=None):
        return {"content": self._blocks}


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.messages = self

    def create(self, **kw):
        self.requests.append(copy.deepcopy(kw))
        return self.responses.pop(0)


def run(tmp_path, responses, condition="gui", budget=20):
    env = FakeEnv(condition)
    client = FakeClient(responses)
    cfg = EpisodeConfig(task_id="t", task_prompt="Do the thing.", condition=condition,
                        step_budget=budget, seed=0)
    res = run_native_episode(env, cfg, client=client, runs_dir=tmp_path, run_id="r",
                             retry=RetryPolicy(base_delay_s=0), sleep=lambda s: None)
    return res, env, client


def test_batch_runs_in_order_and_every_call_is_answered(tmp_path):
    res, env, client = run(tmp_path, [
        Resp([{"type": "text", "text": "logging in"},
              tool_use(1, "left_click", {"coordinate": [10, 20]}),
              tool_use(2, "type", {"text": "hi"}),
              tool_use(3, "key", {"text": "Return", "repeat": 2})]),
        Resp([tool_use(4, "done", {"message": "ok"}, computer=False)], stop="tool_use"),
    ])
    assert res.status == "done" and res.final_message == "ok" and res.steps == 4
    assert env.calls == [("click", 10, 20, 1, 1, None), ("type", "hi"), ("key", "Return", 2)]
    second = client.requests[1]["messages"]
    # Assistant turn passed back unchanged, then one result per call with toolset_name.
    assert second[1]["role"] == "assistant"
    assert second[1]["content"] == [
        {"type": "text", "text": "logging in"},
        tool_use(1, "left_click", {"coordinate": [10, 20]}),
        tool_use(2, "type", {"text": "hi"}),
        tool_use(3, "key", {"text": "Return", "repeat": 2})]
    results = second[2]["content"]
    assert [r["tool_use_id"] for r in results] == ["tu1", "tu2", "tu3"]
    assert all(r["toolset_name"] == "computer" for r in results)
    assert client.requests[0]["tools"][0] == {"type": "computer_toolset_20260801"}
    assert {t.get("name") for t in client.requests[0]["tools"][1:]} == {"done"}


def test_failure_skips_rest_of_batch(tmp_path):
    res, env, client = run(tmp_path, [
        Resp([tool_use(1, "left_click", {"coordinate": [-5, 0]}),
              tool_use(2, "type", {"text": "never"})]),
        Resp([tool_use(3, "done", {"message": "x"}, computer=False)]),
    ])
    results = client.requests[1]["messages"][2]["content"]
    assert results[0]["is_error"] and "off screen" in results[0]["content"]
    assert results[1] == {"type": "tool_result", "tool_use_id": "tu2",
                          "toolset_name": "computer", "is_error": True, "content": NOT_EXECUTED}
    assert ("type", "never") not in env.calls


def test_screenshot_and_zoom_return_images(tmp_path):
    _, env, client = run(tmp_path, [
        Resp([tool_use(1, "screenshot", {}), tool_use(2, "zoom", {"region": [0, 0, 100, 50]})]),
        Resp([tool_use(3, "done", {"message": "x"}, computer=False)]),
    ])
    results = client.requests[1]["messages"][2]["content"]
    assert all(r["content"][0]["type"] == "image" for r in results)


def test_step_budget_counts_actions_not_turns(tmp_path):
    res, env, client = run(tmp_path, [
        Resp([tool_use(i, "key", {"text": "Tab"}) for i in range(5)]),
    ], budget=3)
    assert res.status == "budget_exhausted" and res.steps == 3
    assert len(client.requests) == 1


def test_wait_is_free_until_the_wait_cap(tmp_path, monkeypatch):
    """Waits don't use the step budget until FREE_WAIT_S in total."""
    from harness import native_loop
    res, env, _ = run(tmp_path, [
        Resp([tool_use(i, "wait", {"duration": 0}) for i in range(5)]
             + [tool_use(9, "done", {"message": "x"}, computer=False)]),
    ], budget=3)
    assert res.status == "done" and res.steps == 1  # only `done` counted
    monkeypatch.setattr(native_loop, "FREE_WAIT_S", 2)
    res, _, _ = run(tmp_path / "cap", [
        Resp([tool_use(i, "wait", {"duration": 1}) for i in range(6)]),
    ], budget=3)
    assert res.status == "budget_exhausted" and res.steps == 3  # 2 free, then 3 counted


def test_shell_available_only_with_source_and_output_capped(tmp_path):
    _, _, client = run(tmp_path, [Resp([tool_use(1, "done", {"message": "x"}, False)])])
    assert "shell" not in {t.get("name") for t in client.requests[0]["tools"]}

    _, env, client = run(tmp_path / "rw", [
        Resp([tool_use(1, "shell", {"cmd": "ls"}, computer=False)]),
        Resp([tool_use(2, "done", {"message": "x"}, computer=False)]),
    ], condition="gui_rw")
    names = {t.get("name") for t in client.requests[0]["tools"]}
    assert {"shell", "restart_app", "done"} <= names
    result = client.requests[1]["messages"][2]["content"][0]
    assert "toolset_name" not in result and len(result["content"]) < 4200


def test_refusal_ends_episode(tmp_path):
    res, _, _ = run(tmp_path, [Resp([{"type": "text", "text": ""}], stop="refusal")])
    assert res.status == "model_error" and res.error == "refusal"


def test_observation_actions_do_not_use_the_budget(tmp_path):
    res, _, client = run(tmp_path, [
        Resp([tool_use(1, "screenshot", {}), tool_use(2, "screenshot", {}),
              tool_use(3, "left_click", {"coordinate": [1, 1]})]),
        Resp([tool_use(4, "done", {"message": "x"}, computer=False)]),
    ], budget=2)
    assert res.status == "done" and res.steps == 2


def test_turn_cap_stops_an_episode_that_only_looks(tmp_path):
    res, _, client = run(tmp_path, [Resp([tool_use(i, "screenshot", {})]) for i in range(10)],
                         budget=3)
    assert res.status == "budget_exhausted" and len(client.requests) == 6
