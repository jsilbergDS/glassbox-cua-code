from unittest import mock

from harness import docker_env


def test_xdotool_runs_with_a_utf8_locale():
    # Without it, `xdotool type -- "£"` fails in the browser container.
    env = docker_env.DockerEnvironment.__new__(docker_env.DockerEnvironment)
    env.browser = "b"
    with mock.patch("subprocess.run") as run:
        env.type("£ 12.50 €")
    cmd = run.call_args.args[0]
    assert cmd[:2] == ["docker", "exec"]
    assert "LANG=C.UTF-8" in cmd and "LC_ALL=C.UTF-8" in cmd
    assert cmd[-1] == "£ 12.50 €"


def test_final_diff_drops_python_bytecode():
    from harness.docker_env import drop_artifacts
    diff = ("diff --git a/app/x.py b/app/x.py\n--- a/app/x.py\n+++ b/app/x.py\n@@ -1 +1 @@\n-a\n+b\n"
            "diff --git a/app/__pycache__/x.cpython-311.pyc b/app/__pycache__/x.cpython-311.pyc\n"
            "GIT binary patch\nliteral 10\nabc\n"
            "diff --git a/lib/y.pyc b/lib/y.pyc\nBinary files differ\n")
    out = drop_artifacts(diff)
    assert out.startswith("diff --git a/app/x.py") and "pycache" not in out and "y.pyc" not in out
    assert drop_artifacts("") == ""
