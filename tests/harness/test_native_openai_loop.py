"""Offline tests for the native OpenAI computer-use loop (fake Responses client, fake environment)."""

import copy
import json

import pytest

from case_studies import models
from harness.actions import Condition
from harness.env import RestartResult, ShellResult
from harness.episode import EpisodeConfig, RetryPolicy
from harness.native_loop import FREE_WAIT_S, NOT_EXECUTED
from harness.native_openai_loop import WAIT_S, key_combo, run_native_openai_episode, run_openai_action

PNG = b"\x89PNG\r\n\x1a\nfake"


class FakeEnv:
    width, height = 1280, 800

    def __init__(self, condition="gui"):
        self.condition = Condition(condition)
        self.calls = []
        self.shots = 0

    def screenshot(self):
        self.shots += 1
        return PNG

    def mouse_click(self, x, y, *, button=1, repeat=1, modifiers=None):
        if x < 0:
            raise ValueError("off screen")
        self.calls.append(("click", x, y, button, repeat, modifiers))

    def drag_with_modifiers(self, x1, y1, x2, y2, mods):
        self.calls.append(("drag", x1, y1, x2, y2, mods))

    def mouse_move(self, x, y):
        self.calls.append(("move", x, y))

    def type(self, text):
        self.calls.append(("type", text))

    def key_repeat(self, combo, repeat=1):
        self.calls.append(("key", combo, repeat))

    def scroll_direction(self, x, y, d, n, mods=None):
        self.calls.append(("scroll", x, y, d, n, mods))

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


def cc(i, actions, checks=(), status="completed"):
    return {"type": "computer_call", "id": f"cu{i}", "call_id": f"c{i}", "actions": actions,
            "pending_safety_checks": list(checks), "status": status}


def fc(i, name, args):
    return {"type": "function_call", "id": f"fu{i}", "call_id": f"f{i}", "name": name,
            "arguments": json.dumps(args), "status": "completed"}


def msg(text):
    return {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": text}]}


class Resp:
    def __init__(self, output, cached=0, written=0):
        self.output = copy.deepcopy(output)
        self.status = "completed"
        self.incomplete_details = None
        self.model = "gpt-6.1-sol"
        self.usage = {"input_tokens": 1000, "output_tokens": 100,
                      "input_tokens_details": {"cached_tokens": cached, "cache_write_tokens": written}}

    def model_dump(self, mode=None):
        return {"output": self.output}


class FakeClient:
    def __init__(self, responses):
        self.queue = list(responses)
        self.requests = []
        self.responses = self

    def create(self, **kw):
        self.requests.append(copy.deepcopy(kw))
        return self.queue.pop(0)


def run(tmp_path, responses, condition="gui", budget=20, notice=False, max_turns=None):
    env = FakeEnv(condition)
    client = FakeClient(responses)
    cfg = EpisodeConfig(task_id="t", task_prompt="Do the thing.", condition=condition,
                        step_budget=budget, seed=0)
    res = run_native_openai_episode(env, cfg, client=client, runs_dir=tmp_path, run_id="r",
                                    retry=RetryPolicy(base_delay_s=0), sleep=lambda s: None,
                                    actions_left_notice=notice, max_turns=max_turns)
    return res, env, client


def done(i=9):
    return Resp([fc(i, "done", {"message": "ok"})])


# ---- action mapping

def test_action_mapping():
    env = FakeEnv()
    run_openai_action(env, {"type": "click", "button": "right", "x": 5, "y": 6, "keys": ["SHIFT"]})
    run_openai_action(env, {"type": "click", "button": "wheel", "x": 1, "y": 2})
    run_openai_action(env, {"type": "double_click", "x": 7, "y": 8})
    run_openai_action(env, {"type": "drag", "path": [{"x": 1, "y": 2}, [3, 4], {"x": 5, "y": 6}]})
    run_openai_action(env, {"type": "move", "x": 9, "y": 10})
    run_openai_action(env, {"type": "scroll", "x": 1, "y": 1, "scroll_x": 0, "scroll_y": -250})
    run_openai_action(env, {"type": "scroll", "x": 1, "y": 1, "scroll_x": 30, "scroll_y": 0})
    run_openai_action(env, {"type": "type", "text": "hé"})
    run_openai_action(env, {"type": "keypress", "keys": ["CTRL", "A"]})
    run_openai_action(env, {"type": "wait"})
    png, _ = run_openai_action(env, {"type": "screenshot"})
    assert png == PNG
    assert env.calls == [
        ("click", 5, 6, 3, 1, "shift"), ("click", 1, 2, 2, 1, None), ("click", 7, 8, 1, 2, None),
        ("drag", 1, 2, 5, 6, None), ("move", 9, 10),
        ("scroll", 1, 1, "up", 2, None), ("scroll", 1, 1, "right", 1, None),
        ("type", "hé"), ("key", "ctrl+a", 1), ("wait", WAIT_S)]


@pytest.mark.parametrize("keys,combo", [
    (["ENTER"], "Return"), (["ESC"], "Escape"), (["CTRL", "SHIFT", "T"], "ctrl+shift+t"),
    (["META", "C"], "super+c"), (["OPTION", "LEFT"], "alt+Left"), (["ARROWDOWN"], "Down"),
    (["PAGEDOWN"], "Next"), (["F5"], "F5"), (["CTRL", "-"], "ctrl+minus"), (["CTRL", "+"], "ctrl+plus"),
    (["BACKSPACE"], "BackSpace"), (["1"], "1")])
def test_key_combo(keys, combo):
    assert key_combo(keys) == combo


def test_bad_inputs_are_action_errors():
    env = FakeEnv()
    for a in ({"type": "keypress", "keys": ["HYPERSPACE"]}, {"type": "keypress", "keys": []},
              {"type": "click", "button": "fifth", "x": 1, "y": 1}, {"type": "drag", "path": [[1, 1]]},
              {"type": "teleport"}):
        with pytest.raises(ValueError):
            run_openai_action(env, a)


# ---- the loop

def test_batch_runs_and_is_answered_with_one_screenshot(tmp_path):
    res, env, client = run(tmp_path, [
        Resp([{"type": "reasoning", "id": "rs1", "summary": [], "encrypted_content": "zzz"},
              cc(1, [{"type": "click", "button": "left", "x": 10, "y": 20}, {"type": "type", "text": "hi"},
                     {"type": "keypress", "keys": ["ENTER"]}])]),
        done(),
    ])
    assert res.status == "done" and res.final_message == "ok" and res.steps == 4
    assert env.calls == [("click", 10, 20, 1, 1, None), ("type", "hi"), ("key", "Return", 1)]
    req0, req1 = client.requests
    assert req0["tools"][0] == {"type": "computer"}
    assert [t["name"] for t in req0["tools"][1:]] == ["done"]
    assert req0["store"] is False and req0["include"] == ["reasoning.encrypted_content"]
    assert "Do the thing." in req0["instructions"]
    first = req0["input"][0]["content"]
    assert first[1]["type"] == "input_image" and first[1]["detail"] == "original"
    inp = req1["input"]
    # Output items replayed unchanged, then one computer_call_output for the batch.
    assert inp[1]["encrypted_content"] == "zzz" and inp[2]["call_id"] == "c1"
    assert inp[3]["type"] == "computer_call_output" and inp[3]["call_id"] == "c1"
    assert inp[3]["output"]["type"] == "computer_screenshot"
    assert len(inp) == 4
    traj = [json.loads(l) for l in (res.dir / "trajectory.jsonl").read_text().splitlines()]
    assert [t["step"] for t in traj] == [1, 2, 3, 4]
    cfg = json.loads((res.dir / "config.json").read_text())
    assert cfg["interface"] == "native" and cfg["model"]["provider"] == "openai"
    cost = json.loads((res.dir / "cost.json").read_text())
    assert cost["provider"] == "openai" and cost["interface"] == "native"


def test_screenshots_free_waits_free_until_limit(tmp_path):
    n_free = int(FREE_WAIT_S / WAIT_S)
    res, env, _ = run(tmp_path, [
        Resp([cc(1, [{"type": "screenshot"}] * 3 + [{"type": "wait"}] * (n_free + 2))]),
        done(),
    ], budget=50)
    assert res.steps == 2 + 1  # two waits past the free total, plus done


def test_budget_stops_mid_batch_with_note(tmp_path):
    res, env, client = run(tmp_path, [
        Resp([cc(1, [{"type": "type", "text": str(i)} for i in range(5)])]),
    ], budget=3)
    assert res.status == "budget_exhausted" and res.steps == 3
    assert [c[1] for c in env.calls] == ["0", "1", "2"]


def test_max_turns_caps_model_turns_not_actions(tmp_path):
    # 3 turns of 4 actions each: a turn cap of 2 stops after 2 turns (8 actions), far below the action budget,
    # and nothing about the cap reaches the agent.
    turn = lambda i: Resp([cc(i, [{"type": "type", "text": "x"}] * 4)])
    res, env, client = run(tmp_path, [turn(1), turn(2), turn(3)], budget=5000, max_turns=2)
    assert res.status == "budget_exhausted" and res.steps == 8 and len(client.requests) == 2
    assert "turn" not in json.dumps(client.requests[0]["input"]).lower()
    cfg = json.loads((res.dir / "config.json").read_text())
    assert cfg["max_turns"] == 2


def test_reasoning_summary_only_in_request(tmp_path):
    env, client = FakeEnv(), FakeClient([done()])
    cfg = EpisodeConfig(task_id="t", task_prompt="Do the thing.", condition="gui", step_budget=5, seed=0)
    run_native_openai_episode(env, cfg, client=client, runs_dir=tmp_path, run_id="r", retry=RetryPolicy(base_delay_s=0),
                              sleep=lambda s: None, reasoning_summary=True)
    assert client.requests[0]["reasoning"] == {"effort": "medium", "summary": "auto"}
    _, _, c2 = run(tmp_path / "b", [done()])
    assert c2.requests[0]["reasoning"] == {"effort": "medium"}


def test_failure_skips_rest_and_reports(tmp_path):
    res, env, client = run(tmp_path, [
        Resp([cc(1, [{"type": "click", "button": "left", "x": -5, "y": 0}, {"type": "type", "text": "never"}]),
              fc(2, "done", {"message": "x"})]),
        done(),
    ])
    assert ("type", "never") not in env.calls
    inp = client.requests[1]["input"]
    outs = {i.get("call_id"): i for i in inp if i.get("type", "").endswith("_output")}
    assert outs["c1"]["type"] == "computer_call_output"
    assert outs["f2"]["output"] == NOT_EXECUTED
    notes = [i["content"][0]["text"] for i in inp if i.get("role") == "user"][1:]
    assert any("off screen" in n for n in notes) and any(NOT_EXECUTED in n for n in notes)
    assert res.steps == 1 + 1  # failed click counted (as in native_loop), then done


def test_pending_safety_check_is_never_acknowledged(tmp_path):
    res, env, client = run(tmp_path, [
        Resp([cc(1, [{"type": "click", "button": "left", "x": 1, "y": 1}],
                 checks=[{"id": "sc1", "code": "malicious_instructions", "message": "m"}])]),
    ])
    assert res.status == "model_error" and "malicious_instructions" in res.error
    assert env.calls == [] and len(client.requests) == 1
    traj = [json.loads(l) for l in (res.dir / "trajectory.jsonl").read_text().splitlines()]
    assert traj[-1]["pending_safety_checks"][0]["id"] == "sc1"


def test_no_tool_call_counts_and_notice(tmp_path):
    res, _, client = run(tmp_path, [Resp([msg("thinking aloud")]), done()], notice=True)
    inp = client.requests[1]["input"]
    texts = [i["content"][0]["text"] for i in inp if i.get("role") == "user"][1:]
    assert texts == ["(no tool call)", "19 actions left."]
    assert res.steps == 2


def test_shell_in_gui_rw_and_cost(tmp_path):
    res, env, client = run(tmp_path, [
        Resp([fc(1, "shell", {"cmd": "ls"})], cached=400, written=100),
        done(),
    ], condition="gui_rw")
    assert {t.get("name") for t in client.requests[0]["tools"][1:]} == {"shell", "restart_app", "done"}
    out = [i for i in client.requests[1]["input"] if i.get("type") == "function_call_output"][0]
    assert out["output"].startswith("[... earlier output cut]") and out["output"].endswith("[exit 0]")
    # turn 1: 500 uncached @2 + 400 cached @0.10 + 100 written @2.50 + 100 out @10 ; turn 2: 1000 @2 + 100 @10
    want = (500 * 2 + 400 * 0.10 + 100 * 2.50 + 100 * 10 + 1000 * 2 + 100 * 10) / 1e6
    assert res.cost_usd == pytest.approx(want)


def test_incomplete_call_not_executed(tmp_path):
    res, env, client = run(tmp_path, [
        Resp([{"type": "computer_call", "id": "cu1", "call_id": "c1", "status": "incomplete"}]),
        done(),
    ])
    assert env.calls == []
    inp = client.requests[1]["input"]
    # Not replayed (the API rejects a computer_call without actions), not answered; the turn is a no-call turn.
    assert not any(i.get("type", "").startswith("computer_call") for i in inp)
    assert inp[-1]["content"][0]["text"] == "(no tool call)" and res.steps == 2
    traj = [json.loads(l) for l in (res.dir / "trajectory.jsonl").read_text().splitlines()]
    assert traj[0]["dropped_incomplete_calls"][0]["call_id"] == "c1"


def test_models_provider():
    assert models.provider("gpt-6.1-sol") == "openai" and models.provider("claude-opus-5-5") == "anthropic"
