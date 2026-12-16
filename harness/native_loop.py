"""Native-interface agent loop for Claude: Anthropic's computer-use toolset.

The loop the provider designed: one growing conversation, the `computer_toolset_20260801`
member tools, several actions per turn, and screenshots only when the model asks for one.
Beside the computer toolset the model gets the harness's own tools (harness/actions.py):
shell, restart_app and done, with the descriptions in harness/prompts/tools.json.
harness/native_openai_loop.py is the OpenAI counterpart; both share the environment, prompt
templates, step budget, screen resolution and run-log format.

Conversation rules from the API (Claude Opus 5.5): history is append-only and assistant
content goes back unchanged (thinking blocks are bound to it); every tool_use gets a
tool_result in the next user message; computer results echo "toolset_name": "computer";
after a failed action the rest of the batch is answered "Not executed: ...".

A step is one executed action that acts on the app (or shell / restart_app / done).
Observation-only members (screenshot, zoom, cursor_position) don't use the step budget;
a turn cap of 2 x step_budget stops an episode that only looks. `wait` is free too, up to
FREE_WAIT_S seconds of waiting in total per episode: task budgets are sized from scripted
solutions, which wait for page loads without counting it. Waits beyond that count again,
so waiting can't stall an episode.
"""

from __future__ import annotations

import base64
import platform
import random
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

import anthropic

from harness import actions as A
from harness import prompts
from harness.env import execute_action
from harness.episode import REPO_ROOT, EpisodeConfig, EpisodeResult, RetryPolicy, _git_info
from harness.model_io import Usage
from harness.pricing import ANTHROPIC_PRICES
from harness.runlog import EpisodeLogger, new_run_id, safe_id

TOOLSET = "computer_toolset_20260801"
CUSTOM_TOOLS = ("shell", "restart_app", "done")
NOT_EXECUTED = "Not executed: an earlier computer action in this turn failed."
MAX_WAIT_S = 30
OBSERVE_ONLY = frozenset({"screenshot", "zoom", "cursor_position"})
FREE_WAIT_S = 300  # total seconds of `wait` per episode that don't use the step budget
BUDGET_RULE = "wait-free"  # names the step accounting above; recorded in config.json
# Opt-in (run_native_episode(actions_left_notice=True); off by default): after each turn's
# results the user message also says how many budgeted actions are left.
ACTIONS_LEFT = "{n} actions left."


def _png_block(png: bytes) -> dict[str, Any]:
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                        "data": base64.b64encode(png).decode("ascii")}}


def _xy(v: Any) -> tuple[int, int]:
    if not (isinstance(v, (list, tuple)) and len(v) == 2):
        raise ValueError(f"expected [x, y], got {v!r}")
    return int(v[0]), int(v[1])


def run_computer_action(env: Any, name: str, args: dict[str, Any]) -> tuple[list[dict], str]:
    """Execute one computer-toolset member. Returns (tool_result content, one-line summary)."""
    mods = args.get("text") if name.endswith(("click", "drag")) or name == "scroll" else None
    coord = args.get("coordinate")
    x, y = _xy(coord) if coord is not None else (None, None)
    clicks = {"left_click": (1, 1), "right_click": (3, 1), "middle_click": (2, 1),
              "double_click": (1, 2), "triple_click": (1, 3)}
    if name == "screenshot":
        return [_png_block(env.screenshot())], "screenshot"
    if name == "zoom":
        x0, y0, x1, y1 = (int(v) for v in args["region"])
        return [_png_block(env.zoom(x0, y0, x1, y1))], f"zoom {x0},{y0},{x1},{y1}"
    if name in clicks:
        button, repeat = clicks[name]
        env.mouse_click(x, y, button=button, repeat=repeat, modifiers=mods)
    elif name == "left_click_drag":
        (x1, y1), (x2, y2) = _xy(args["start_coordinate"]), _xy(args["coordinate"])
        env.drag_with_modifiers(x1, y1, x2, y2, mods)
    elif name == "mouse_move":
        env.mouse_move(x, y)
    elif name == "left_mouse_down":
        env.mouse_down()
    elif name == "left_mouse_up":
        env.mouse_up()
    elif name == "cursor_position":
        cx, cy = env.cursor_position()
        return [{"type": "text", "text": f"X={cx}, Y={cy}"}], "cursor_position"
    elif name == "scroll":
        env.scroll_direction(x, y, args["scroll_direction"], int(args.get("scroll_amount", 3)),
                             mods)
    elif name == "type":
        env.type(args["text"])
    elif name == "key":
        env.key_repeat(args["text"], int(args.get("repeat", 1)))
    elif name == "hold_key":
        env.hold_key(args["text"], float(args.get("duration", 1)))
    elif name == "wait":
        env.wait(min(float(args.get("duration", 1)), MAX_WAIT_S))
    else:
        raise ValueError(f"unknown computer action {name!r}")
    return [{"type": "text", "text": "OK"}], name


def run_native_episode(
    env: Any,
    cfg: EpisodeConfig,
    *,
    model: str = "claude-opus-5-5",
    effort: str = "medium",
    max_tokens: int = 16_000,
    runs_dir: Path | str = REPO_ROOT / "runs",
    run_id: str | None = None,
    episode_id: str | None = None,
    retry: RetryPolicy | None = None,
    client: Any = None,
    sleep: Callable[[float], None] = time.sleep,
    actions_left_notice: bool = False,
    max_turns: int | None = None,  # model-turn cap, never shown to the agent; default 2 x step_budget
) -> EpisodeResult:
    if env.condition != cfg.condition:
        raise ValueError(f"env condition {env.condition.value} != config {cfg.condition.value}")
    retry = retry or RetryPolicy()
    rng = random.Random(cfg.seed)
    client = client or anthropic.Anthropic(max_retries=0, timeout=300.0)
    price = ANTHROPIC_PRICES[model]
    run_id = run_id or new_run_id()
    episode_id = episode_id or safe_id(
        f"{cfg.task_id}.{cfg.condition.value}.{cfg.variant}.{model}.native.r{cfg.repeat}")

    rendered = prompts.render(cfg.condition, cfg.variant, cfg.task_prompt,
                              step_budget=cfg.step_budget)
    custom = [t for t in prompts.tool_specs(cfg.condition) if t.name in CUSTOM_TOOLS]
    tools: list[dict[str, Any]] = [{"type": TOOLSET}] + [
        {"name": t.name, "description": t.description, "input_schema": t.parameters}
        for t in custom]
    obs = prompts.observation_strings()
    log = EpisodeLogger(runs_dir, run_id, episode_id)
    request_base = {
        "model": model, "max_tokens": max_tokens, "system": rendered.system, "tools": tools,
        "thinking": {"type": "adaptive"}, "output_config": {"effort": effort},
        # Automatic caching of the growing conversation prefix.
        "cache_control": {"type": "ephemeral"},
    }
    log.write_json("config.json", {
        "run_id": run_id, "episode_id": episode_id,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "interface": "native", "budget_rule": BUDGET_RULE,
        "task": {"id": cfg.task_id, "app_id": cfg.app_id, "prompt": cfg.task_prompt,
                 "category": cfg.category},
        "episode": asdict(cfg) | {"condition": cfg.condition.value},
        "screen": {"width": env.width, "height": env.height},
        "prompt": {**rendered.hashes(), "variant": cfg.variant, "system": rendered.system,
                   "all_prompt_file_sha256": prompts.all_hashes()},
        "tools": tools,
        "model": {"provider": "anthropic", "model": model, "effort": effort,
                  "max_tokens": max_tokens, "thinking": request_base["thinking"],
                  "toolset": TOOLSET, "server_side_fallbacks": False,
                  # True only when the prompt states the limit (variant neutral_budget).
                  "budget_shown_to_agent": rendered.budget_shown,
                  "price_per_mtok": price.to_dict(), "sdk_version": anthropic.__version__},
        "retry": asdict(retry), "max_turns": max_turns,
        **({"actions_left_notice": ACTIONS_LEFT} if actions_left_notice else {}),
        "environment": env.metadata(),
        "harness": {"git": _git_info(), "python": platform.python_version()},
    })

    total_usage, total_cost = Usage(), 0.0
    per_turn: list[dict[str, Any]] = []
    status, final_message, error = "budget_exhausted", None, None
    waited_s = 0.0
    steps = 0
    n_actions = 0  # every executed action, budget or not; numbers screens/
    try:
        first = env.screenshot()
        log.save_screen(0, first)
        messages: list[Any] = [{"role": "user", "content": [
            {"type": "text", "text": obs["initial_screenshot_label"]}, _png_block(first)]}]
    except Exception as exc:
        status, error, messages = "env_error", f"{type(exc).__name__}: {exc}", []

    turn_cap = max_turns if max_turns is not None else 2 * cfg.step_budget
    turn = 0
    while status != "env_error" and steps < cfg.step_budget and turn < turn_cap:
        turn += 1
        t0 = time.monotonic()
        attempt, retries = 0, []
        while True:
            try:
                resp = client.messages.create(**request_base, messages=messages)
                break
            except Exception as exc:
                transient = isinstance(exc, anthropic.APIConnectionError) or (
                    isinstance(exc, anthropic.APIStatusError)
                    and (exc.status_code in (408, 409, 429) or exc.status_code >= 500))
                if attempt >= retry.max_retries or not transient:
                    status, error = "model_error", f"{type(exc).__name__}: {exc}"
                    break
                d = retry.delay(attempt, rng)
                retries.append({"attempt": attempt, "error": str(exc)[:300], "delay_s": d})
                sleep(d)
                attempt += 1
        if status == "model_error":
            log.log_step({"step": steps + 1, "turn": turn, "error": error, "retries": retries})
            break

        u = resp.usage
        usage = Usage(input_tokens=u.input_tokens or 0, output_tokens=u.output_tokens or 0,
                      cache_read_tokens=getattr(u, "cache_read_input_tokens", None) or 0,
                      cache_write_tokens=getattr(u, "cache_creation_input_tokens", None) or 0)
        cost = price.cost(usage)
        total_usage += usage
        total_cost += cost
        per_turn.append({"turn": turn, "usage": usage.to_dict(), "cost_usd": cost,
                         "retries": len(retries)})
        # Append-only: the assistant content goes back exactly as received.
        messages.append({"role": "assistant", "content": resp.to_dict()["content"]})
        turn_info = {
            "turn": turn, "latency_s": round(time.monotonic() - t0, 3), "retries": retries,
            "response": {"text": "\n".join(b.text for b in resp.content if b.type == "text"),
                         "stop_reason": resp.stop_reason, "model": resp.model,
                         "raw": resp.model_dump(mode="json")},
            "usage": usage.to_dict(), "cost_usd": cost, "cum_cost_usd": total_cost,
        }

        if resp.stop_reason == "refusal":
            status, error = "model_error", "refusal"
            log.log_step({"step": steps + 1, **turn_info, "error": error})
            break

        calls = [b for b in resp.content if b.type == "tool_use"]
        if not calls:
            steps += 1
            log.log_step({"step": steps, **turn_info, "action": None,
                          "outcome": {"ok": False, "summary": obs["no_action"],
                                      "error": "no tool call"}})
            messages.append({"role": "user", "content": [
                {"type": "text", "text": obs["no_action"]}] + _left(actions_left_notice, cfg, steps)})
            continue

        results: list[dict[str, Any]] = []
        failed = done = False
        for i, call in enumerate(calls):
            is_computer = (getattr(call, "toolset_name", None) == "computer"
                           or call.name not in CUSTOM_TOOLS)
            base = {"type": "tool_result", "tool_use_id": call.id}
            if is_computer:
                base["toolset_name"] = "computer"
            counts = not (is_computer and call.name in OBSERVE_ONLY)
            if is_computer and call.name == "wait":
                counts = waited_s >= FREE_WAIT_S
                waited_s += min(float((call.input or {}).get("duration", 1)), MAX_WAIT_S)
            if failed or done or (counts and steps >= cfg.step_budget):
                results.append(base | {"is_error": True, "content": NOT_EXECUTED})
                continue
            steps += counts
            args = dict(call.input or {})
            record: dict[str, Any] = {"step": steps, "t": time.time(), "interface": "native",
                                      "action": {"name": call.name, "args": args},
                                      "counts_toward_budget": counts}
            if i == 0:
                record |= turn_info
            if len(calls) > 1:
                record["batch"] = {"index": i, "size": len(calls)}
            try:
                if is_computer:
                    content, summary = run_computer_action(env, call.name, args)
                    results.append(base | {"content": content})
                    ok = True
                else:
                    action = A.parse_action(call.name, args)
                    if not A.is_available(action.NAME, cfg.condition):
                        raise A.ActionParseError(f"{action.NAME} is not available")
                    outcome = A_execute(env, action)
                    ok, summary = outcome["ok"], outcome["summary"]
                    record |= outcome["record"]
                    # Long output: keep the tail (cfg.shell_output_chars).
                    text = outcome["text"]
                    if len(text) > cfg.shell_output_chars:
                        text = "[... earlier output cut]\n" + text[-cfg.shell_output_chars:]
                    results.append(base | {"content": text,
                                           **({"is_error": True} if not ok else {})})
                    if isinstance(action, A.Done):
                        done, final_message = True, action.message
                    if outcome.get("shell_log"):
                        log.log_shell(steps, *outcome["shell_log"])
                    if isinstance(action, A.RestartApp):
                        try:  # snapshot the source at each restart (temporary changes)
                            log.save_restart_diff(steps, env.final_diff())
                        except Exception as exc:  # never let bookkeeping end an episode
                            log.log_shell(steps, "restart diff snapshot failed", repr(exc), "error")
                record["outcome"] = {"ok": ok, "summary": summary, "error": None}
            except (A.ActionParseError, ValueError, KeyError, TypeError) as exc:
                failed = True
                msg = f"error: {exc}"
                results.append(base | {"is_error": True, "content": msg})
                record["outcome"] = {"ok": False, "summary": msg, "error": str(exc)}
            except Exception as exc:  # the workspace itself broke
                status, error = "env_error", f"{type(exc).__name__}: {exc}"
                record["error"] = error
                log.log_step(record)
                break
            try:
                n_actions += 1
                record["screenshot"] = log.save_screen(n_actions, env.screenshot())
            except Exception as exc:
                status, error = "env_error", f"{type(exc).__name__}: {exc}"
            log.log_step(record)
            if status == "env_error":
                break
        if status == "env_error":
            break
        if done:
            status = "done"
            break
        messages.append({"role": "user", "content": results + _left(actions_left_notice, cfg, steps)})
        if cfg.max_cost_usd is not None and total_cost >= cfg.max_cost_usd:
            status = "cost_cap"
            break

    try:
        diff = env.final_diff()
    except Exception as exc:
        diff, error = "", error or f"final_diff failed: {type(exc).__name__}: {exc}"
    log.finalize(final_diff=diff, cost={
        "model": model, "interface": "native", "price_per_mtok": price.to_dict(),
        "total_usage": total_usage.to_dict(), "total_cost_usd": total_cost,
        "turns": per_turn,
        "episode": {"status": status, "steps": steps, "turns": turn,
                    "actions": n_actions,
                    "final_message": final_message, "error": error},
    })
    return EpisodeResult(run_id=run_id, episode_id=episode_id, dir=log.dir, status=status,
                         steps=steps, final_message=final_message, cost_usd=total_cost,
                         usage=total_usage, error=error)


def _left(enabled: bool, cfg: EpisodeConfig, steps: int) -> list[dict[str, Any]]:
    """The opt-in actions-left notice, as a text block after the turn's tool results."""
    if not enabled:
        return []
    return [{"type": "text", "text": ACTIONS_LEFT.format(n=max(0, cfg.step_budget - steps))}]


def A_execute(env: Any, action: A.Action) -> dict[str, Any]:
    """Run shell / restart_app / done (harness.env.execute_action) and format the tool result."""
    outcome = execute_action(env, action)
    out: dict[str, Any] = {"ok": outcome.ok, "summary": outcome.summary, "record": {},
                           "text": outcome.summary}
    if outcome.shell is not None:
        sh = outcome.shell
        st = "timed out" if sh.timed_out else f"exit {sh.exit_code}"
        out["text"] = f"{sh.output}\n[{st}]" if sh.output else f"[{st}]"
        out["record"]["shell"] = asdict(sh)
        out["shell_log"] = (f"$ {sh.cmd}", sh.output, st)
    if outcome.restart is not None:
        rs = outcome.restart
        out["text"] = ("restarted" if rs.ok else "restart failed") + (
            f"\n{rs.output}" if rs.output else "")
        out["record"]["restart"] = asdict(rs)
        out["shell_log"] = ("restart_app", rs.output, "ok" if rs.ok else "failed")
    if isinstance(action, A.Done):
        out["text"] = "done"
    return out
