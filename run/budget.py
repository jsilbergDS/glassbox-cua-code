"""Cumulative API spend ledger with a hard cap on all spend (validation attempts, episodes,
case studies, release notes, judge calls).

Every script that spends charges the ledger (`charge`) and asks before starting work
(`check(estimate)`), which raises BudgetExceeded instead of crossing the cap. One file
(runs/spend-ledger.json), guarded by a lock so parallel workers can share it. The cap is
CAP_USD, or the ledger's own "cap_usd" once the file exists (edit it there to raise the cap).
"""

from __future__ import annotations

import fcntl
import json
import time
from contextlib import contextmanager
from pathlib import Path

LEDGER = Path(__file__).resolve().parents[1] / "runs" / "spend-ledger.json"
CAP_USD = 800.0


class BudgetExceeded(RuntimeError):
    pass


@contextmanager
def _locked():
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"cap_usd": CAP_USD, "entries": []}
        yield data
        LEDGER.write_text(json.dumps(data, indent=1))


def spent() -> float:
    if not LEDGER.exists():
        return 0.0
    return round(sum(e["usd"] for e in json.loads(LEDGER.read_text())["entries"]), 4)


def charge(usd: float, what: str) -> float:
    with _locked() as data:
        data["entries"].append({"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                "usd": round(float(usd), 4), "what": what})
        return round(sum(e["usd"] for e in data["entries"]), 4)


def check(estimate: float, what: str = "") -> None:
    """Refuse work whose estimated cost would take the total past the cap."""
    total = spent()
    cap = json.loads(LEDGER.read_text()).get("cap_usd", CAP_USD) if LEDGER.exists() else CAP_USD
    if total + estimate > cap:
        raise BudgetExceeded(f"{what}: spent ${total:.2f} + estimate ${estimate:.2f} > cap ${cap:.0f}")
