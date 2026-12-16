"""Invariant tests that need no running app.

Live isolation tests are in test_live.py (marked `live`, run on the Docker host).
"""

import ast
import json
from pathlib import Path

import pytest

from tasks.schema import load_spec, spec_paths

ROOT = Path(__file__).resolve().parents[2]
# Every task's checker and variant checker (tasks/<id>/checker.py, tasks/<id>/variant_checker.py).
CHECKERS = sorted(p for name in ("checker.py", "variant_checker.py") for p in (ROOT / "tasks").glob(f"*/{name}"))
SPECS = spec_paths(ROOT)
UPSTREAM = {a["case_id"]: a for a in
           json.loads((ROOT / "apps/upstream_versions.json").read_text())["apps"]}
SLUG_TO_CASE = {a["slug"]: cid for cid, a in UPSTREAM.items()}

# Checkers read the DB they're handed and nothing else. No HTTP, sockets,
# processes, file access to the app, or imports of app code.
ALLOWED_IMPORTS = {"re", "json", "datetime", "decimal", "math", "collections", "itertools",
                   "functools", "typing", "dataclasses"}
FORBIDDEN_CALLS = {"open", "exec", "eval", "compile", "__import__"}


@pytest.mark.parametrize("path", CHECKERS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_checker_only_reads_the_db_it_is_given(path):
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            mods = [(node.module or "").split(".")[0]]
        else:
            mods = []
        for m in mods:
            assert m in ALLOWED_IMPORTS, f"{path.parent.name}/{path.name} imports {m!r}"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in FORBIDDEN_CALLS, f"{path.parent.name}/{path.name} calls {node.func.id}()"
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert "check" in fns and [a.arg for a in fns["check"].args.args] == ["db"]


def test_every_spec_has_a_checker_that_exists():
    for p in SPECS:
        spec = load_spec(p, check_files=True, repo_root=ROOT)
        assert (ROOT / spec.checker).exists()


def test_evaldb_never_talks_to_the_app():
    src = (ROOT / "eval/evaldb.py").read_text()
    assert "-db-1" in src and "-app-1" not in src
    for word in ("urllib", "requests", "http.client", "socket", "curl"):
        assert word not in src, f"eval/evaldb.py mentions {word}"


@pytest.mark.parametrize("path", SPECS, ids=lambda p: p.parent.name)
def test_task_versions_exclude_sweeper_bench_bugs(path):
    """The tasks were chosen to avoid SWEeper-Bench's bugs: for an app in SWEeper-Bench,
    the benchmark's own bug is absent from every task's version."""
    spec = load_spec(path)
    case = SLUG_TO_CASE.get(spec.app_name)
    if case is None:
        return  # not a SWEeper-Bench app (e.g. Paperless)
    # Either the version is SWEeper's reference (fixed) commit, or the versioned base
    # snapshot's record shows the reference commit is its ancestor or the fix was applied.
    ref = UPSTREAM[case]["reference_commit"]
    if spec.app_commit == ref[:len(spec.app_commit)]:
        manifest = json.loads((ROOT / f"apps/{spec.app_name}/snapshot/manifest.json").read_text())
        assert manifest["commit"] == ref
    else:
        rec = json.loads((ROOT / f"apps/{spec.app_name}/snapshot/versions/"
                                 f"{spec.app_commit[:12]}.json").read_text())
        assert rec["commit"].startswith(spec.app_commit), spec.id
        assert rec["sweeper_reference"] == ref, spec.id
        assert rec["sweeper_fix"] in ("ancestor", "applied"), spec.id


# Isolation (config side): no DB on the agent's networks, no network for the shell.
def test_compose_keeps_db_off_the_agent_networks():
    import yaml

    for compose in (ROOT / "apps").glob("*/compose.yml"):
        doc = yaml.safe_load(compose.read_text())
        services = doc["services"]
        if "db" in services:
            assert services["db"]["networks"] == ["eval_net"], compose
        else:
            # No DB server (SQLite or a file datastore): the data dir is mounted into the app
            # container outside the source tree the agent sees, and never into anything else.
            # "${EPISODE_DIR:?}/db:/data[:ro]": the source may itself contain ":".
            pairs = [str(v).rsplit("}", 1)[-1].split(":")[:2]
                     for v in services["app"].get("volumes", []) if str(v).startswith("${")]
            src_mounts = [t for s, t in pairs if s == "/src"]
            data_mounts = [t for s, t in pairs if s == "/db"]
            assert data_mounts, f"{compose}: no data dir mount"
            assert not any(d.startswith(sm) for d in data_mounts for sm in src_mounts), compose
        # Every service but the app (DB, broker, search index, ...) is on eval_net only.
        for name, svc in services.items():
            if name != "app":
                assert svc.get("networks", ["eval_net"]) in (["eval_net"], {"eval_net": None}), \
                    (compose, name)
        assert all(n.get("internal") for n in doc["networks"].values()), compose
    browser = yaml.safe_load((ROOT / "workspace/compose.browser.yml").read_text())
    assert browser["services"]["browser"]["networks"] == ["app_net"]
    shell = yaml.safe_load((ROOT / "workspace/compose.shell.yml").read_text())["services"]["shell"]
    assert shell["network_mode"] == "none"
    assert "networks" not in shell
    assert shell["cap_drop"] == ["ALL"] and shell["read_only"] is True


def test_browser_policy_blocks_devtools_and_script_urls():
    policy = json.loads((ROOT / "workspace/browser/policy.json").read_text())
    assert policy["DeveloperToolsAvailability"] == 2
    for pattern in ("javascript:*", "devtools://*", "view-source:*", "file://*", "chrome://*"):
        assert pattern in policy["URLBlocklist"]
