"""API keys for the host-side harness, from ~/.config/glassbox/env (KEY=value lines).

Keys live only on the host. They are never passed into episode containers, so the
agent's workspace never sees them.
"""

from __future__ import annotations

import os
from pathlib import Path

ENV_FILE = Path.home() / ".config/glassbox/env"


def load_keys(required: tuple[str, ...] = ("ANTHROPIC_API_KEY",)) -> None:
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    missing = [k for k in required if not os.environ.get(k)]
    if missing:
        raise SystemExit(f"missing {', '.join(missing)}: add to {ENV_FILE}")
