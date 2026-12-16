"""The native loop's opt-in actions-left notice (run_native_episode(actions_left_notice=True)).
The flag is off by default, and then no notice is added to the conversation sent to the API.
On: each turn's user message ends with "N actions left."."""

import copy
import json
from types import SimpleNamespace as NS

from harness.actions import Condition
from harness.episode import EpisodeConfig, RetryPolicy
from harness.native_loop import run_native_episode

PNG = b"\x89PNG\r\n\x1a\nfake"


class Env:
    width, height = 1280, 800

    def __init__(self):
        self.condition = Condition("gui")

    def screenshot(self):
        return PNG

    def mouse_click(self, x, y, *, button=1, repeat=1, modifiers=None):
        pass

    def type(self, text):
        pass

    def final_diff(self):
        return ""

    def metadata(self):
        return {"fake": True}


def tu(i, name, inp, computer=True):
    d = {"type": "tool_use", "id": f"tu{i}", "name": name, "input": inp}
    if computer:
        d["toolset_name"] = "computer"
    return d


class Resp:
    def __init__(self, blocks):
        self._b = blocks
        self.content = [NS(**b) for b in blocks]
        self.stop_reason, self.model = "tool_use", "claude-opus-5-5"
        self.usage = NS(input_tokens=10, output_tokens=1, cache_read_input_tokens=0,
                        cache_creation_input_tokens=0)

    def to_dict(self):
        return {"content": copy.deepcopy(self._b)}

    def model_dump(self, mode=None):
        return {"content": self._b}


class Client:
    def __init__(self, rs):
        self.rs, self.requests, self.messages = list(rs), [], self

    def create(self, **kw):
        self.requests.append(copy.deepcopy(kw))
        return self.rs.pop(0)


SCRIPT = [[tu(1, "left_click", {"coordinate": [1, 2]}), tu(2, "type", {"text": "x"})],
          [{"type": "text", "text": "thinking aloud"}],  # no tool call
          [tu(3, "done", {"message": "ok"}, computer=False)]]


def go(tmp_path, name, **kw):
    client = Client([Resp(copy.deepcopy(b)) for b in SCRIPT])
    cfg = EpisodeConfig(task_id="t", task_prompt="Do it.", condition="gui", step_budget=10, seed=0)
    res = run_native_episode(Env(), cfg, client=client, runs_dir=tmp_path, run_id=name,
                             retry=RetryPolicy(base_delay_s=0), sleep=lambda s: None, **kw)
    return res, client.requests


def test_off_by_default_is_unchanged(tmp_path):
    _, default = go(tmp_path, "a")
    _, off = go(tmp_path, "b", actions_left_notice=False)
    assert json.dumps(default) == json.dumps(off)
    last = default[-1]["messages"]
    # exactly the pre-flag conversation: no extra blocks anywhere
    assert [m["role"] for m in last] == ["user", "assistant", "user", "assistant", "user"]
    assert [b["type"] for b in last[2]["content"]] == ["tool_result", "tool_result"]
    assert last[4]["content"] == [{"type": "text", "text": "(no tool call)"}]
    assert "actions left" not in json.dumps(default)
    (cfg,) = list((tmp_path / "a").glob("*/config.json"))
    assert "actions_left_notice" not in json.loads(cfg.read_text())


def test_on_appends_the_notice_each_turn(tmp_path):
    res, on = go(tmp_path, "c", actions_left_notice=True)
    _, off = go(tmp_path, "d")
    assert res.status == "done"
    last_on, last_off = on[-1]["messages"], off[-1]["messages"]
    assert last_on[2]["content"][:-1] == last_off[2]["content"]
    assert last_on[2]["content"][-1] == {"type": "text", "text": "8 actions left."}
    # a turn without a tool call counts as a step (as before), and also gets the notice
    assert last_on[4]["content"] == [{"type": "text", "text": "(no tool call)"},
                                     {"type": "text", "text": "7 actions left."}]
    assert on[0] == off[0]  # the first request (system, tools, first screen) is unchanged
    (cfg,) = list((tmp_path / "c").glob("*/config.json"))
    assert json.loads(cfg.read_text())["actions_left_notice"] == "{n} actions left."
