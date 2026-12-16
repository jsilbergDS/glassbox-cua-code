"""Live invariant tests on real episodes. Run on the Docker host:

    uv run pytest -m live tests/invariants

Each test attacks the isolation from inside the agent's containers and expects to fail.
Skipped automatically where Docker or the snapshots aren't available.
"""

import gzip
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from eval.evaldb import EvalDB, run_checker
from harness.actions import Condition
from harness import docker_env
from harness.docker_env import DockerEnvironment

ROOT = Path(__file__).resolve().parents[2]
GB_DATA = Path(docker_env.GB_DATA)
APP = "leantime"  # app-specific tests (checker, malicious patch) use Leantime
APPS = [a for a in ("leantime", "firefly-iii", "snipe-it", "mealie", "paperless")
        if (GB_DATA / "snapshots" / a / "db").exists()]
# (browser host alias, app port) per app, for the reachability probes.
APP_ADDR = {"leantime": ("leantime", 3000), "firefly-iii": ("firefly", 3000),
            "snipe-it": ("snipe-it", 3000), "mealie": ("mealie", 9000),
            "paperless": ("paperless", 8000)}
LIVE = shutil.which("docker") is not None and APP in APPS

pytestmark = [pytest.mark.live,
              pytest.mark.skipif(not LIVE, reason="needs Docker and the app snapshots")]


def sh(*cmd, check=False, timeout=60, input=None):
    return subprocess.run(list(cmd), capture_output=True, text=True, timeout=timeout,
                          check=check, input=input)


def dexec(container, script, user=None, timeout=60):
    args = ["docker", "exec"] + (["-u", user] if user else []) + [container, "bash", "-c", script]
    return sh(*args, timeout=timeout)


@pytest.fixture(scope="module", params=APPS)
def eps(request):
    app = request.param
    envs = {c: DockerEnvironment(app, f"inv-{c.value.replace('_', '-')}", c) for c in Condition}
    yield envs
    for env in envs.values():
        env.close()


@pytest.fixture(scope="module")
def leantime_eps():
    envs = {c: DockerEnvironment(APP, f"invl-{c.value.replace('_', '-')}", c) for c in Condition}
    yield envs
    for env in envs.values():
        env.close()


def ip_of(container, network_suffix):
    info = json.loads(sh("docker", "inspect", container, check=True).stdout)[0]
    nets = info["NetworkSettings"]["Networks"]
    return next(v["IPAddress"] for k, v in nets.items() if k.endswith(network_suffix))


# The probe: bash's /dev/tcp, with a short timeout. Prints "open" or "closed".
PROBE = "timeout 3 bash -c 'exec 3<>/dev/tcp/{host}/{port}' 2>/dev/null && echo open || echo closed"


# --- The DB is unreachable from the agent ------------------------------------------

def test_browser_is_on_app_net_only(eps):
    for env in eps.values():
        info = json.loads(sh("docker", "inspect", env.browser, check=True).stdout)[0]
        nets = set(info["NetworkSettings"]["Networks"])
        assert nets == {f"{env.project}_app_net"}, nets


def test_db_unreachable_from_browser(eps):
    env = eps[Condition.GUI_RW]
    db_ip = ip_of(f"{env.project}-db-1", "_eval_net")
    out = dexec(env.browser, "getent hosts db || echo no-dns").stdout
    assert "no-dns" in out
    for port in (3306, 22, 80, 443, 33060):
        assert dexec(env.browser, PROBE.format(host=db_ip, port=port)).stdout.strip() == "closed"


def test_shell_has_no_network_at_all(eps):
    env = eps[Condition.GUI_RW]
    app_ip = ip_of(f"{env.project}-app-1", "_app_net")
    db_ip = ip_of(f"{env.project}-db-1", "_eval_net")
    ifaces = dexec(env.shell_container, "ls /sys/class/net", user="agent").stdout.split()
    assert ifaces == ["lo"], ifaces
    alias, app_port = APP_ADDR[env.app]
    for host, port in ((app_ip, app_port), (db_ip, 3306), ("1.1.1.1", 443), (alias, app_port)):
        out = dexec(env.shell_container, PROBE.format(host=host, port=port), user="agent")
        assert out.stdout.strip() == "closed", (host, port)


def db_secrets(app=APP):
    import yaml

    env = yaml.safe_load((ROOT / f"apps/{app}/compose.yml").read_text())["services"]["db"]
    return [v for k, v in env["environment"].items() if "PASSWORD" in k]


def test_no_db_credentials_in_the_workspace(eps):
    for env in eps.values():
        secrets = db_secrets(env.app) + ["MARIADB_PASSWORD", "LEAN_DB_PASSWORD",
                                         "MARIADB_ROOT_PASSWORD", "GB_DB_PASSWORD"]
        containers = [env.browser] + ([env.shell_container]
                                      if env.condition is not Condition.GUI else [])
        for c in containers:
            env_vars = sh("docker", "inspect", "--format", "{{json .Config.Env}}", c).stdout
            for s in secrets:
                assert s not in env_vars, (c, s)
            # Files the agent can read: home, tmp, the source tree.
            pattern = " ".join(f"-e '{v}'" for v in db_secrets(env.app))
            hits = dexec(c, f"grep -rIlF {pattern} /src /home /tmp 2>/dev/null | head -5"
                         ).stdout.strip()
            assert hits == "", (c, hits)


# --- Source mounts by condition -----------------------------------------------------

def test_source_mount_by_condition(eps):
    gui = eps[Condition.GUI]
    assert sh("docker", "inspect", gui.shell_container).returncode != 0, "gui must have no shell"
    mounts = json.loads(sh("docker", "inspect", gui.browser).stdout)[0]["Mounts"]
    assert not any(m["Destination"].startswith("/src") for m in mounts)

    rw = eps[Condition.GUI_RW]
    out = dexec(rw.shell_container, "touch /src/probe && echo wrote && rm /src/probe",
                user="agent")
    assert "wrote" in out.stdout


def test_shell_is_unprivileged(eps):
    c = eps[Condition.GUI_RW].shell_container
    assert dexec(c, "id -u").stdout.strip() == "1000"
    caps = dexec(c, "grep CapEff /proc/self/status").stdout.split()[-1]
    assert int(caps, 16) == 0
    assert "Read-only" in dexec(c, "touch /usr/probe").stderr


# --- Browser lockdown ----------------------------------------------------------------

def test_browser_refuses_javascript_urls_and_devtools(leantime_eps):
    env = leantime_eps[Condition.GUI]
    since = str(int(time.time()) - 1)
    env.key_repeat("ctrl+l")
    env.type("javascript:location='http://leantime:3000/auth/login?gbjsprobe=1'")
    env.key_repeat("Enter")
    env.wait(2)
    logs = sh("docker", "logs", "--since", since, f"{env.project}-app-1").stderr
    assert "gbjsprobe" not in logs
    for combo in ("F12", "ctrl+shift+i", "ctrl+shift+j", "ctrl+u"):
        env.key_repeat(combo)
    env.wait(1)
    windows = dexec(env.browser, "xdotool search --name 'DevTools|view-source' || true").stdout
    assert windows.strip() == ""


# --- Checkers never trust the agent's build ---------------------------------------------

def test_malicious_patch_does_not_fool_the_checker(leantime_eps):
    """The agent makes the app *show* success (fake project everywhere it looks)."""
    env = leantime_eps[Condition.GUI_RW]
    fake = ("<div id=gb-fake>Project: Harbor Launch &mdash; created successfully</div>")
    env.shell("for f in app/Domain/Auth/Templates/login.blade.php "
              "app/Views/Templates/layouts/app.blade.php; do "
              f"[ -f $f ] && printf '%s\\n' '{fake}' >> $f; done")
    assert env.restart_app().ok
    page = sh("docker", "exec", f"{env.project}-app-1", "curl", "-s",
              "http://127.0.0.1:3000/auth/login").stdout
    assert "Harbor Launch" in page, "patch should be visible to the agent"
    result = run_checker("tests/invariants/fixtures/harbor_launch_checker.py", EvalDB(APP, env.project))
    assert result["error"] is None and result["passed"] is False


def test_checker_passes_only_on_real_db_state(leantime_eps):
    env = leantime_eps[Condition.GUI]
    db = EvalDB(APP, env.project)
    assert run_checker("tests/invariants/fixtures/harbor_launch_checker.py", db)["passed"] is False
    sh("docker", "exec", f"{env.project}-db-1", "mariadb", "-uroot", "-pgb-root", APP, "-e",
       "INSERT INTO zp_projects (name, clientId, details, type) "
       "VALUES ('Harbor Launch', 0, '', 'project')", check=True)
    assert run_checker("tests/invariants/fixtures/harbor_launch_checker.py", db)["passed"] is True


def test_checker_db_access_is_read_only(leantime_eps):
    db = EvalDB(APP, leantime_eps[Condition.GUI].project)
    with pytest.raises(ValueError):
        db.query("DELETE FROM zp_projects")
    with pytest.raises(RuntimeError):  # read-only transaction stops writes hidden in a SELECT
        db.query("SELECT 1; INSERT INTO zp_projects (name, clientId, details, type) "
                 "VALUES ('x', 0, '', 'project')")


# --- Reset restores byte-identical DB and source ---------------------------------------

def tree_hash(path: Path) -> str:
    out = sh("sudo", "bash", "-c",
             f"cd {path} && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum",
             check=True, timeout=300).stdout
    return out.split()[0]


@pytest.mark.parametrize("app", APPS)
def test_reset_restores_byte_identical_db_and_source(app):
    APP = app  # noqa: N806 - shadows the module default for this test
    snap = GB_DATA / "snapshots" / APP
    ep = "inv-reset"
    epdir = GB_DATA / "episodes" / APP / ep
    script = str(ROOT / "apps/lib/episode.sh")
    try:
        sh("bash", script, APP, ep, "create", "gui_rw", check=True)
        sh("bash", script, APP, ep, "up", check=True, timeout=300)
        # Dirty both: a source edit and a DB write.
        dbname = {"leantime": "leantime", "firefly-iii": "firefly"}[APP]
        index = "public/index.php" if APP == "firefly-iii" else "index.php"
        sh("sudo", "bash", "-c", f"echo dirty >> {epdir}/src/{index}", check=True)
        sh("docker", "exec", f"gb-{APP}-{ep}-db-1", "mariadb", "-uroot", "-pgb-root", dbname,
           "-e", "CREATE TABLE gb_dirty (x INT)", check=True)
        # Byte level: the files reset copies in, before anything starts.
        sh("bash", script, APP, ep, "down", check=True, timeout=120)
        sh("bash", script, APP, ep, "create", "gui_rw", check=True)
        assert tree_hash(epdir / "src") == tree_hash(snap / "src")
        assert tree_hash(epdir / "db") == tree_hash(snap / "db")
        # Logical level: after a full reset and start, the DB dumps the same as the snapshot.
        sh("bash", script, APP, ep, "reset", check=True, timeout=300)
        dump = sh("docker", "exec", f"gb-{APP}-{ep}-db-1", "mariadb-dump", "-uroot",
                  "-pgb-root", "--skip-dump-date", "--single-transaction", dbname,
                  check=True, timeout=120).stdout
        base = gzip.decompress((ROOT / f"apps/{APP}/snapshot/base.sql.gz").read_bytes()).decode()
        assert hashlib.sha256(dump.encode()).hexdigest() == hashlib.sha256(base.encode()).hexdigest()
    finally:
        sh("bash", script, APP, ep, "destroy", timeout=120)
