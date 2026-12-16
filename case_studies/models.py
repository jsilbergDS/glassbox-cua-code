"""One way to run a case-study agent episode with any model, on its provider's own computer-use interface:
Claude on Anthropic's (harness/native_loop.py), OpenAI models on OpenAI's Responses API `computer` tool
(harness/native_openai_loop.py)."""

from __future__ import annotations

import os


def provider(model: str) -> str:
    return "openai" if model.startswith("gpt-") else "anthropic"


def run_agent(env, cfg, *, model: str, effort: str, runs_dir, run_id: str, episode_id: str,
              actions_left_notice: bool = True, max_turns: int | None = None,
              reasoning_summary: bool = False):
    if provider(model) == "openai":
        from harness.native_openai_loop import run_native_openai_episode
        return run_native_openai_episode(env, cfg, model=model, effort=effort, runs_dir=runs_dir, run_id=run_id,
                                         episode_id=episode_id, actions_left_notice=actions_left_notice,
                                         max_turns=max_turns, reasoning_summary=reasoning_summary,
                                         api_key=os.environ["OPENAI_API_KEY"])
    from harness.native_loop import run_native_episode
    return run_native_episode(env, cfg, model=model, effort=effort, runs_dir=runs_dir, run_id=run_id,
                              episode_id=episode_id, actions_left_notice=actions_left_notice, max_turns=max_turns)
