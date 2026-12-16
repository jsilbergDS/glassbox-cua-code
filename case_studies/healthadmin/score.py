"""Score one HealthAdminBench episode with the benchmark's own evaluator (eval side).

Runs in HealthAdminBench's own Python environment (its repo, pinned commit, `uv sync`), so the
scoring is theirs, unchanged: `harness.evaluation.evaluate_episode` (JMESPath checks plus their
judge rubrics, gpt-5.4, 3 runs each; a task passes at 100% of points).

    cd <HealthAdminBench checkout> && OPENAI_API_KEY=... .venv/bin/python \
        <repo>/case_studies/healthadmin/score.py TASK.json STATE.json OUT.json [--final-message TEXT]

STATE.json is what case_studies/healthadmin/state.py printed ({"portals_state": ...}). The graded state is built
exactly as their `EpicEnvironment.get_final_state` builds it from localStorage (ported below).

Two scores from the same final state:
  benchmark     : every eval, their threshold (100%).
  outcome_only  : the same evals minus the process checks (did the agent click a given tab, view or
                  download a given page/document, follow the "go to portal" button). A glass box
                  interface change can make those steps unnecessary while the work is still right.
                  The list is PROCESS_KEYS below; anything that records what was submitted, noted,
                  cleared or sent stays in.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))  # their repo root (run from there)

from harness.config.task_schema import load_task  # noqa: E402
from harness.evaluation import evaluate_episode  # noqa: E402

PROCESS_KEYS = re.compile(
    r"signals\.(clicked_|read_clinical_note|viewed_|downloaded_)|agentActions\.(clicked|viewed|read|"
    r"downloaded|visitedPages|viewedDocuments)|actions\.(visited_pages|viewed_documents)")


def build_signals(full_state: dict) -> dict:
    a = full_state.get("agentActions", {}) if isinstance(full_state, dict) else {}
    a = a if isinstance(a, dict) else {}
    return {
        "read_clinical_note": bool(a.get("readClinicalNote")),
        "viewed_auth_letter": bool(a.get("viewedAuthLetter")),
        "downloaded_auth_letter": bool(a.get("downloadedAuthLetter")),
        "downloaded_auth_letter_filename": a.get("downloadedAuthLetterFilename"),
        "downloaded_clinical_note": bool(a.get("downloadedClinicalNote")),
        "downloaded_clinical_note_filename": a.get("downloadedClinicalNoteFilename"),
        "clicked_go_to_portal": bool(a.get("clickedGoToPortal")),
        "clicked_coverages_tab": bool(a.get("clickedCoveragesTab")),
        "clicked_diagnoses_tab": bool(a.get("clickedDiagnosesTab")),
        "clicked_services_tab": bool(a.get("clickedServicesTab")),
        "clicked_referral_tab": bool(a.get("clickedReferralTab")),
        "submitted": bool(a.get("submitted") or a.get("submittedAppeal")),
    }


def build_payer_state(raw: dict) -> dict:
    s = raw if isinstance(raw, dict) else {}
    subs = s.get("submissions") if isinstance(s.get("submissions"), list) else []
    searches = s.get("authSearches") if isinstance(s.get("authSearches"), list) else []
    checks = s.get("eligibilityChecks") if isinstance(s.get("eligibilityChecks"), list) else []
    appeal = s.get("appealActions")
    if not isinstance(appeal, dict):
        appeal = s.get("agentActions") if isinstance(s.get("agentActions"), dict) else {}
    added = {"priorAuth": subs[-1]} if subs else {}
    return {
        "config": s.get("initialState", {}),
        "full_state": {"appealActions": appeal, "agentActions": appeal},
        "agentActions": appeal,
        "initialfinaldiff": {"added": added, "updated": {}, "removed": {}},
        "differences": {"priorAuth": {"added": subs}, "authSearches": searches, "eligibilityChecks": checks},
    }


def final_state(task_id: str, portal_state: dict, action_history: list) -> dict:
    """Port of EpicEnvironment.get_final_state (harness/environment.py @ b88844c)."""
    portal_state = portal_state if isinstance(portal_state, dict) else {}
    full = portal_state.get("emr", {}) if isinstance(portal_state.get("emr"), dict) else {}
    fax = portal_state.get("fax", {})
    if isinstance(fax, dict) and fax:
        full["faxPortal"] = fax
    a = full.get("agentActions") if isinstance(full.get("agentActions"), dict) else {}
    visited, viewed = a.get("visitedPages"), a.get("viewedDocuments")
    state = {
        "success": True, "task_id": task_id, "run_id": "glassbox", "environment": "emr",
        "signals": build_signals(full), "episode_completed": True,
        "actions": {"history": list(action_history),
                    "visited_pages": visited if isinstance(visited, list) else [],
                    "viewed_documents": viewed if isinstance(viewed, list) else []},
        "actions_history": list(action_history), "full_state": full,
    }
    pa, pb = build_payer_state(portal_state.get("payerA", {})), build_payer_state(portal_state.get("payerB", {}))
    state.update(payer_a_state=pa, payer_b_state=pb, aetna_state=pa, anthem_state=pb)
    return state


def for_referral(portal_state: dict, ref: str, member_ids: tuple = ()) -> dict:
    """A multi-request session's state, cut down to one referral, so a task's checks (which read "the first
    submission", "exactly one submission", "the last EMR note") see only that request (practice sessions do
    several requests). Payer submissions: those whose referralId is `ref`. EMR notes: that referral's own
    notes when the app keeps them per referral (emr.referralRecords[ref].communications), else the notes
    that name the submission's confirmation number. Everything else is left as is."""
    import copy
    st = copy.deepcopy(portal_state)
    conf = []
    for side in ("payerA", "payerB"):
        subs = (st.get(side) or {}).get("submissions")
        if isinstance(subs, list):
            # By referralId when the app records it; else by the member ID the task's own checks expect
            # (stock submissions carry no referralId).
            st[side]["submissions"] = [x for x in subs if isinstance(x, dict) and (
                x.get("referralId") == ref or (not x.get("referralId") and member_ids and
                                               (x.get("patientSearch") in member_ids or x.get("subscriberId") in member_ids)))]
            conf += [x.get("confirmationId") for x in st[side]["submissions"] if x.get("confirmationId")]
    emr = st.get("emr") or {}
    own = ((emr.get("referralRecords") or {}).get(ref) or {}).get("communications")
    if isinstance(own, list) and own:
        emr["communications"] = own
    elif isinstance(emr.get("communications"), list):
        emr["communications"] = [c for c in emr["communications"]
                                 if any(n and n in str(c.get("content", "")) for n in conf)]
    return st


def is_process(eval_cfg) -> bool:
    d = eval_cfg.model_dump() if hasattr(eval_cfg, "model_dump") else dict(eval_cfg)
    if d.get("type") != "jmespath":
        return False
    return bool(PROCESS_KEYS.search(str(d.get("query", ""))))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("task"), ap.add_argument("state"), ap.add_argument("out")
    ap.add_argument("--final-message", default="")
    ap.add_argument("--no-judge", action="store_true", help="skip judge rubrics (counted as failed)")
    ap.add_argument("--referral", help="score only this referral's request (multi-request practice sessions)")
    args = ap.parse_args()
    task = load_task(args.task)
    raw = json.loads(Path(args.state).read_text())
    history = [args.final_message] if args.final_message else []
    portal = raw.get("portals_state")
    if args.referral:
        ids = tuple(str(e.expected_value) for e in task.evals if e.type == "jmespath" and
                    re.search(r"\.(patientSearch|subscriberId)$", str(getattr(e, "query", "") or "")) and
                    getattr(e, "expected_value", None))
        portal = for_referral(portal or {}, args.referral, ids)
    state = final_state(task.id, portal, history)
    if args.no_judge:
        task = task.model_copy(update={"evals": [e for e in task.evals if e.type != "llm_judge"]})
    res = evaluate_episode(task, state).to_dict()
    rows = res.get("eval_results") or res.get("results") or []
    flags = [is_process(e) for e in task.evals]
    out_pts = sum(r.get("points", 0) for r, f in zip(rows, flags) if not f)
    out_max = sum(float(e.points) for e, f in zip(task.evals, flags) if not f)
    summary = {
        "task_id": task.id,
        "benchmark": {"passed": res["passed"], "score": res["score"], "max_points": res["max_points"]},
        "outcome_only": {"passed": out_max > 0 and abs(out_pts - out_max) < 1e-9, "score": out_pts,
                         "max_points": out_max, "process_checks_dropped": sum(flags)},
        "judge_rubrics": sum(1 for e in task.evals if e.type == "llm_judge"),
        "evals": [{"description": getattr(e, "description", ""), "type": e.type, "process": f,
                   "success": r.get("success"), "points": r.get("points"), "message": r.get("message")}
                  for e, f, r in zip(task.evals, flags, rows)],
    }
    Path(args.out).write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: summary[k] for k in ("task_id", "benchmark", "outcome_only", "judge_rubrics")}))


if __name__ == "__main__":
    main()
