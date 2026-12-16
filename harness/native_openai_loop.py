"""Native-interface agent loop for OpenAI models: the Responses API `computer` tool.

The OpenAI counterpart of harness/native_loop.py (Claude's computer-use toolset). Same contract:
same EpisodeConfig, environment, prompt template (as `instructions`), step budget, turn cap, cost cap,
shell / restart_app / done tools (same descriptions, here as function tools beside the computer
tool), action accounting, run-log files and EpisodeResult. Only the wire format differs.

Conversation: one growing, client-held input list (store=False, encrypted reasoning included and
replayed), the stateless pattern OpenAI documents: every item of each response's `output` goes back
unchanged, then one output per call (`computer_call_output` with a screenshot of the screen after
the call's action batch; `function_call_output` for function tools).

Accounting (identical to native_loop): a step is one executed action that acts on the app, or
shell / restart_app / done. `screenshot` is free; `wait` is free until FREE_WAIT_S seconds of waits
in total (OpenAI's wait has no duration: each waits WAIT_S, as in OpenAI's reference action
handlers). A turn cap of 2 x step_budget stops an episode that only looks. Each action of a batched
`computer_call` counts separately, as each member call of a Claude turn does. After a failed action
the rest of the turn is not executed; computer_call_output can carry only a screenshot, so the
error and the not-executed notice go in a user message after the turn's outputs.

Safety checks: a computer_call with pending_safety_checks needs a human's acknowledgement. Nothing
here acknowledges one: the call is not executed and the episode ends with status "model_error",
error "pending_safety_check: ..." (logged), as Claude's refusals end with "model_error", "refusal".
"""

from __future__ import annotations

import base64
import json
import platform
import random
import re
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

import openai

from harness import actions as A
from harness import prompts
from harness.episode import REPO_ROOT, EpisodeConfig, EpisodeResult, RetryPolicy, _git_info
from harness.model_io import Usage
from harness.native_loop import (ACTIONS_LEFT, BUDGET_RULE, CUSTOM_TOOLS, FREE_WAIT_S, NOT_EXECUTED,
                                 A_execute)
from harness.pricing import OPENAI_NATIVE_PRICES
from harness.runlog import EpisodeLogger, new_run_id, safe_id

TOOL = {"type": "computer"}
WAIT_S = 2.0  # OpenAI's reference action handlers sleep 2 s per `wait`
OBSERVE_ONLY = frozenset({"screenshot"})
SCROLL_PX_PER_CLICK = 100  # OpenAI's Docker reference handler: wheel clicks = round(delta / 100), >= 1
BUTTONS = {"left": 1, "wheel": 2, "right": 3, "back": 8, "forward": 9}
# OpenAI key names (integration guide's handlers) -> names harness.docker_env.xdotool_combo accepts.
KEYS = {"enter": "Return", "return": "Return", "esc": "Escape", "escape": "Escape", "tab": "Tab",
        "space": "space", "backspace": "BackSpace", "delete": "Delete", "del": "Delete",
        "home": "Home", "end": "End", "pageup": "Prior", "pagedown": "Next", "insert": "Insert",
        "up": "Up", "down": "Down", "left": "Left", "right": "Right", "arrowup": "Up",
        "arrowdown": "Down", "arrowleft": "Left", "arrowright": "Right", "ctrl": "ctrl",
        "control": "ctrl", "shift": "shift", "alt": "alt", "option": "alt", "meta": "super",
        "cmd": "super", "command": "super", "super": "super", "win": "super", "capslock": "Caps_Lock",
        "minus": "minus", "plus": "plus"}
_NO_CREDIT_CODES = frozenset({"insufficient_quota", "credit_balance_exhausted", "billing_hard_limit_reached"})


def _png_url(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def _screenshot_output(call_id: str, png: bytes) -> dict[str, Any]:
    return {"type": "computer_call_output", "call_id": call_id,
            "output": {"type": "computer_screenshot", "image_url": _png_url(png), "detail": "original"}}


def _user_text(text: str) -> dict[str, Any]:
    return {"role": "user", "content": [{"type": "input_text", "text": text}]}


def key_combo(keys: list[str] | tuple[str, ...]) -> str:
    """OpenAI's keys array (e.g. ["CTRL", "A"]) as one combo for docker_env ("ctrl+a")."""
    if not keys:
        raise ValueError("empty keys")
    out = []
    for k in keys:
        k = str(k)
        low = k.lower()
        if low in KEYS:
            out.append(KEYS[low])
        elif re.fullmatch(r"f([1-9]|1[0-2])", low):
            out.append(low.upper())
        elif k == "+":
            out.append("plus")
        elif k == "-":
            out.append("minus")
        elif len(k) == 1:
            # Letters lower-case: xdotool reads "A" as shift+a. Shift is sent as its own key.
            out.append(low if k.isalpha() else k)
        else:
            raise ValueError(f"unknown key: {k!r}")
    return "+".join(out)


def _mods(a: dict[str, Any]) -> str | None:
    keys = a.get("keys") or []
    return key_combo(keys) if keys else None


def _pt(p: Any) -> tuple[int, int]:
    if isinstance(p, dict):
        return int(p["x"]), int(p["y"])
    if isinstance(p, (list, tuple)) and len(p) == 2:
        return int(p[0]), int(p[1])
    raise ValueError(f"bad point {p!r}")


def run_openai_action(env: Any, a: dict[str, Any]) -> tuple[bytes | None, str]:
    """Execute one action of a computer_call. Returns (png if the action is a screenshot, summary)."""
    t = a.get("type")
    if t == "screenshot":
        return env.screenshot(), "screenshot"
    if t in ("click", "double_click"):
        x, y = int(a["x"]), int(a["y"])
        if t == "click":
            button = a.get("button", "left")
            if button not in BUTTONS:
                raise ValueError(f"unknown button {button!r}")
            env.mouse_click(x, y, button=BUTTONS[button], repeat=1, modifiers=_mods(a))
            return None, f"click {button} {x},{y}"
        env.mouse_click(x, y, button=1, repeat=2, modifiers=_mods(a))
        return None, f"double_click {x},{y}"
    if t == "drag":
        path = [_pt(p) for p in a.get("path") or []]
        if len(path) < 2:
            raise ValueError("drag path needs at least two points")
        (x1, y1), (x2, y2) = path[0], path[-1]
        # docker_env drags in a straight line (8 intermediate moves); intermediate path points are
        # not followed (recorded in the summary).
        env.drag_with_modifiers(x1, y1, x2, y2, _mods(a))
        extra = f" (path of {len(path)} points, drawn first to last)" if len(path) > 2 else ""
        return None, f"drag {x1},{y1} -> {x2},{y2}{extra}"
    if t == "move":
        if a.get("keys"):
            raise ValueError("move with held keys is not supported")
        env.mouse_move(int(a["x"]), int(a["y"]))
        return None, f"move {a['x']},{a['y']}"
    if t == "scroll":
        x, y = int(a["x"]), int(a["y"])
        sx, sy = int(a.get("scroll_x") or 0), int(a.get("scroll_y") or 0)
        mods = _mods(a)
        for delta, neg, pos in ((sy, "up", "down"), (sx, "left", "right")):
            if delta:
                clicks = max(1, round(abs(delta) / SCROLL_PX_PER_CLICK))
                env.scroll_direction(x, y, pos if delta > 0 else neg, clicks, mods)
        return None, f"scroll {x},{y} dx={sx} dy={sy}"
    if t == "type":
        env.type(str(a["text"]))
        return None, "type"
    if t == "keypress":
        env.key_repeat(key_combo(a.get("keys") or []), 1)
        return None, f"keypress {'+'.join(map(str, a.get('keys') or []))}"
    if t == "wait":
        env.wait(WAIT_S)
        return None, "wait"
    raise ValueError(f"unknown computer action {t!r}")


def _out_of_credit(exc: BaseException) -> bool:
    codes = {getattr(exc, "code", None), getattr(exc, "type", None)}
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        err = body.get("error", body)
        if isinstance(err, dict):
            codes |= {err.get("code"), err.get("type")}
    return bool(codes & _NO_CREDIT_CODES)


def _transient(exc: BaseException) -> bool:
    if isinstance(exc, openai.APIConnectionError):
        return True
    if isinstance(exc, openai.APIStatusError):
        if exc.status_code == 429 and _out_of_credit(exc):
            return False
        return exc.status_code in (408, 409, 429) or exc.status_code >= 500
    return False


def _get(obj: Any, name: str, default: Any = None) -> Any:
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)


def _item_dict(item: Any) -> dict[str, Any]:
    return item if isinstance(item, dict) else item.model_dump(mode="json", exclude_none=True)


def run_native_openai_episode(
    env: Any,
    cfg: EpisodeConfig,
    *,
    model: str = "gpt-6.1-sol",
    effort: str = "medium",
    max_output_tokens: int = 16_000,
    runs_dir: Path | str = REPO_ROOT / "runs",
    run_id: str | None = None,
    episode_id: str | None = None,
    retry: RetryPolicy | None = None,
    client: Any = None,
    api_key: str | None = None,
    sleep: Callable[[float], None] = time.sleep,
    actions_left_notice: bool = False,  # as native_loop: opt-in
    max_turns: int | None = None,  # model-turn cap, never shown to the agent; default 2 x step_budget
    reasoning_summary: bool = False,  # ask for OpenAI's reasoning summaries (diagnostics); nothing reaches the agent
) -> EpisodeResult:
    if env.condition != cfg.condition:
        raise ValueError(f"env condition {env.condition.value} != config {cfg.condition.value}")
    retry = retry or RetryPolicy()
    rng = random.Random(cfg.seed)
    client = client or openai.OpenAI(api_key=api_key, max_retries=0, timeout=300.0)
    price = OPENAI_NATIVE_PRICES[model]
    run_id = run_id or new_run_id()
    episode_id = episode_id or safe_id(
        f"{cfg.task_id}.{cfg.condition.value}.{cfg.variant}.{model}.native.r{cfg.repeat}")

    rendered = prompts.render(cfg.condition, cfg.variant, cfg.task_prompt,
                              step_budget=cfg.step_budget)
    custom = [t for t in prompts.tool_specs(cfg.condition) if t.name in CUSTOM_TOOLS]
    tools: list[dict[str, Any]] = [dict(TOOL)] + [
        {"type": "function", "name": t.name, "description": t.description, "parameters": t.parameters}
        for t in custom]
    obs = prompts.observation_strings()
    log = EpisodeLogger(runs_dir, run_id, episode_id)
    request_base = {
        "model": model, "instructions": rendered.system, "tools": tools, "tool_choice": "auto",
        "max_output_tokens": max_output_tokens,
        "reasoning": {"effort": effort, **({"summary": "auto"} if reasoning_summary else {})},
        "store": False, "include": ["reasoning.encrypted_content"],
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
        "model": {"provider": "openai", "model": model, "effort": effort,
                  "max_output_tokens": max_output_tokens, "toolset": TOOL["type"],
                  "store": False, "screenshot_detail": "original", "wait_s": WAIT_S,
                  "safety_checks": "never acknowledged; a pending check ends the episode (model_error)",
                  "budget_shown_to_agent": rendered.budget_shown,
                  "price_per_mtok": price.to_dict(), "sdk_version": openai.__version__},
        "retry": asdict(retry), "max_turns": max_turns, "reasoning_summary": reasoning_summary,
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
        items: list[Any] = [{"role": "user", "content": [
            {"type": "input_text", "text": obs["initial_screenshot_label"]},
            {"type": "input_image", "image_url": _png_url(first), "detail": "original"}]}]
    except Exception as exc:
        status, error, items = "env_error", f"{type(exc).__name__}: {exc}", []

    def left() -> list[dict[str, Any]]:
        if not actions_left_notice:
            return []
        return [_user_text(ACTIONS_LEFT.format(n=max(0, cfg.step_budget - steps)))]

    turn_cap = max_turns if max_turns is not None else 2 * cfg.step_budget
    turn = 0
    while status != "env_error" and steps < cfg.step_budget and turn < turn_cap:
        turn += 1
        t0 = time.monotonic()
        attempt, retries = 0, []
        while True:
            try:
                resp = client.responses.create(**request_base, input=items)
                break
            except Exception as exc:
                if attempt >= retry.max_retries or not _transient(exc):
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
        inp = (_get(u, "input_tokens") or 0) if u else 0
        det = _get(u, "input_tokens_details") if u else None
        cached = (_get(det, "cached_tokens") or 0) if det else 0
        written = (_get(det, "cache_write_tokens") or 0) if det else 0
        # cached and written are parts of input_tokens, each billed at its own rate (prompt-caching guide).
        usage = Usage(input_tokens=inp - cached - written, output_tokens=(_get(u, "output_tokens") or 0) if u else 0,
                      cache_read_tokens=cached, cache_write_tokens=written)
        cost = price.cost(usage)
        total_usage += usage
        total_cost += cost
        per_turn.append({"turn": turn, "usage": usage.to_dict(), "cost_usd": cost,
                         "retries": len(retries)})
        output = list(resp.output or [])
        # A call the model did not finish generating (status "incomplete", e.g. at max_output_tokens) is
        # never executed (OpenAI's guidance) and can't go back either: the API rejects a computer_call
        # without actions. It is left out of the history and logged; the turn is
        # then handled like any turn without (complete) calls. Everything else goes back exactly as received.
        dropped = [it for it in output if _get(it, "type") in ("computer_call", "function_call")
                   and _get(it, "status") not in (None, "completed")]
        output = [it for it in output if not any(it is d for d in dropped)]
        items.extend(_item_dict(it) for it in output)
        texts, refusals = [], []
        for it in output:
            if _get(it, "type") == "message":
                for c in _get(it, "content") or []:
                    if _get(c, "type") == "output_text":
                        texts.append(_get(c, "text"))
                    elif _get(c, "type") == "refusal":
                        refusals.append(_get(c, "refusal"))
        incomplete = _get(resp, "incomplete_details")
        turn_info = {
            "turn": turn, "latency_s": round(time.monotonic() - t0, 3), "retries": retries,
            "response": {"text": "\n".join(t for t in texts if t), "stop_reason": _get(resp, "status"),
                         "incomplete_reason": _get(incomplete, "reason") if incomplete else None,
                         "model": _get(resp, "model"), "raw": resp.model_dump(mode="json")},
            "usage": usage.to_dict(), "cost_usd": cost, "cum_cost_usd": total_cost,
            **({"dropped_incomplete_calls": [_item_dict(d) for d in dropped]} if dropped else {}),
        }

        calls = [it for it in output if _get(it, "type") in ("computer_call", "function_call")]
        if refusals and not calls:
            status, error = "model_error", "refusal"
            log.log_step({"step": steps + 1, **turn_info, "error": error})
            break
        if not calls:
            steps += 1
            log.log_step({"step": steps, **turn_info, "action": None,
                          "outcome": {"ok": False, "summary": obs["no_action"],
                                      "error": "no tool call"}})
            items.append(_user_text(obs["no_action"]))
            items.extend(left())
            continue

        safety = [c for c in calls if _get(c, "type") == "computer_call" and _get(c, "pending_safety_checks")]
        if safety:
            checks = [_item_dict(s) for c in safety for s in _get(c, "pending_safety_checks")]
            status = "model_error"
            error = "pending_safety_check: " + "; ".join(
                f"{s.get('code')}: {s.get('message')}" for s in checks)
            log.log_step({"step": steps + 1, **turn_info, "error": error,
                          "pending_safety_checks": checks,
                          "outcome": {"ok": False, "summary": "not executed: pending safety check",
                                      "error": error}})
            break

        outputs: list[dict[str, Any]] = []
        notes: list[str] = []
        failed = done = False
        first_record = True
        last_png: bytes | None = None

        def record_base(name: str, args: dict[str, Any], counts: bool, extra: dict[str, Any]) -> dict[str, Any]:
            nonlocal first_record
            rec: dict[str, Any] = {"step": steps, "t": time.time(), "interface": "native",
                                   "action": {"name": name, "args": args},
                                   "counts_toward_budget": counts, **extra}
            if first_record:
                rec |= turn_info
                first_record = False
            return rec

        for ci, call in enumerate(calls):
            ctype, call_id = _get(call, "type"), _get(call, "call_id")
            batch_meta = {"call": {"index": ci, "size": len(calls), "call_id": call_id}}
            if ctype == "function_call":
                name = _get(call, "name")
                if failed or done or steps >= cfg.step_budget:
                    outputs.append({"type": "function_call_output", "call_id": call_id, "output": NOT_EXECUTED})
                    continue
                steps += 1
                raw = _get(call, "arguments") or "{}"
                rec = record_base(name, {}, True, batch_meta)
                try:
                    args = json.loads(raw)
                    if not isinstance(args, dict):
                        raise A.ActionParseError("arguments are not a JSON object")
                    rec["action"]["args"] = args
                    action = A.parse_action(name, args)
                    if not A.is_available(action.NAME, cfg.condition):
                        raise A.ActionParseError(f"{action.NAME} is not available")
                    outcome = A_execute(env, action)
                    ok, summary = outcome["ok"], outcome["summary"]
                    rec |= outcome["record"]
                    text = outcome["text"]
                    if len(text) > cfg.shell_output_chars:
                        text = "[... earlier output cut]\n" + text[-cfg.shell_output_chars:]
                    outputs.append({"type": "function_call_output", "call_id": call_id, "output": text})
                    if isinstance(action, A.Done):
                        done, final_message = True, action.message
                    if outcome.get("shell_log"):
                        log.log_shell(steps, *outcome["shell_log"])
                    if isinstance(action, A.RestartApp):
                        try:
                            log.save_restart_diff(steps, env.final_diff())
                        except Exception as exc:
                            log.log_shell(steps, "restart diff snapshot failed", repr(exc), "error")
                    rec["outcome"] = {"ok": ok, "summary": summary, "error": None}
                except (A.ActionParseError, ValueError, KeyError, TypeError) as exc:
                    failed = True
                    msg = f"error: {exc}"
                    outputs.append({"type": "function_call_output", "call_id": call_id, "output": msg})
                    rec["outcome"] = {"ok": False, "summary": msg, "error": str(exc)}
                except Exception as exc:
                    status, error = "env_error", f"{type(exc).__name__}: {exc}"
                    rec["error"] = error
                    log.log_step(rec)
                    break
                try:
                    n_actions += 1
                    last_png = env.screenshot()
                    rec["screenshot"] = log.save_screen(n_actions, last_png)
                except Exception as exc:
                    status, error = "env_error", f"{type(exc).__name__}: {exc}"
                log.log_step(rec)
                if status == "env_error":
                    break
                continue

            # computer_call: a batch of actions, answered by one screenshot after the batch.
            acts = _get(call, "actions") or ([_get(call, "action")] if _get(call, "action") else [])
            acts = [_item_dict(a) for a in acts]
            skipped = 0
            for ai, act in enumerate(acts):
                name = act.get("type")
                args = {k: v for k, v in act.items() if k != "type"}
                counts = name not in OBSERVE_ONLY
                if name == "wait":
                    counts = waited_s >= FREE_WAIT_S
                    waited_s += WAIT_S
                if failed or done or (counts and steps >= cfg.step_budget):
                    skipped += 1
                    continue
                steps += counts
                rec = record_base(name, args, counts,
                                  batch_meta | {"batch": {"index": ai, "size": len(acts)}})
                png = None
                try:
                    png, summary = run_openai_action(env, act)
                    rec["outcome"] = {"ok": True, "summary": summary, "error": None}
                except (ValueError, KeyError, TypeError) as exc:
                    failed = True
                    msg = f"error: {exc}"
                    notes.append(f"{name}: {msg}")
                    rec["outcome"] = {"ok": False, "summary": msg, "error": str(exc)}
                except Exception as exc:
                    status, error = "env_error", f"{type(exc).__name__}: {exc}"
                    rec["error"] = error
                    log.log_step(rec)
                    break
                try:
                    n_actions += 1
                    last_png = png if png is not None else env.screenshot()
                    rec["screenshot"] = log.save_screen(n_actions, last_png)
                except Exception as exc:
                    status, error = "env_error", f"{type(exc).__name__}: {exc}"
                log.log_step(rec)
                if status == "env_error":
                    break
            if status == "env_error":
                break
            if skipped:
                notes.append(f"{skipped} of {len(acts)} actions in this call: {NOT_EXECUTED}")
            try:
                png = last_png if last_png is not None else env.screenshot()
            except Exception as exc:
                status, error = "env_error", f"{type(exc).__name__}: {exc}"
                break
            outputs.append(_screenshot_output(call_id, png))
            last_png = png
        if status == "env_error":
            break
        if done:
            status = "done"
            break
        items.extend(outputs)
        items.extend(_user_text(n) for n in notes)
        items.extend(left())
        if cfg.max_cost_usd is not None and total_cost >= cfg.max_cost_usd:
            status = "cost_cap"
            break

    try:
        diff = env.final_diff()
    except Exception as exc:
        diff, error = "", error or f"final_diff failed: {type(exc).__name__}: {exc}"
    log.finalize(final_diff=diff, cost={
        "model": model, "provider": "openai", "interface": "native", "price_per_mtok": price.to_dict(),
        "total_usage": total_usage.to_dict(), "total_cost_usd": total_cost,
        "turns": per_turn,
        "episode": {"status": status, "steps": steps, "turns": turn,
                    "actions": n_actions,
                    "final_message": final_message, "error": error},
    })
    return EpisodeResult(run_id=run_id, episode_id=episode_id, dir=log.dir, status=status,
                         steps=steps, final_message=final_message, cost_usd=total_cost,
                         usage=total_usage, error=error)
