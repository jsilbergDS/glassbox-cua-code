"""Read-only DB access for checkers, from the eval side (the agent's workspace cannot reach any DB).

Queries go straight to the episode's `db` container with `docker exec`, never through
the app's HTTP layer or code, which the agent may have modified. Checkers get an
EvalDB and expose `check(db) -> {"passed": bool, "details": {...}}`.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
from pathlib import Path
from typing import Any

from harness.docker_env import GB_DATA

REPO_ROOT = Path(__file__).resolve().parents[1]

# Per-app DB connection inside the episode's db container (see apps/<app>/compose.yml).
DB_CONFIG = {
    # collation: what the app's tables use (Leantime's differ from the DB default).
    "leantime": {"client": "mariadb", "user": "root", "password": "gb-root",
                 "database": "leantime", "collation": "utf8mb4_unicode_ci"},
    "firefly-iii": {"client": "mariadb", "user": "root", "password": "gb-root",
                    "database": "firefly", "collation": "utf8mb4_unicode_ci"},
    # Postgres via psql inside the db container (local connections are trusted there).
    "paperless": {"client": "psql", "user": "paperless", "database": "paperless"},
    "mealie": {"client": "psql", "user": "mealie", "database": "mealie"},
    "snipe-it": {"client": "mariadb", "user": "root", "password": "gb-root",
                 "database": "snipeit", "collation": "utf8mb4_unicode_ci"},
    # SQLite in the app's data dir ($EPISODE_DIR/db, mounted at /data in the app).
    "karakeep": {"client": "sqlite", "file": "db.db"},
}


class EvalDB:
    def __init__(self, app: str, compose_project: str, gb_data: str = GB_DATA):
        self.cfg = DB_CONFIG[app]
        self.container = f"{compose_project}-db-1"
        # SQLite apps have no DB server: the eval side reads the data dir on the host.
        episode = compose_project.removeprefix(f"gb-{app}-")
        self.data_dir = Path(gb_data) / "episodes" / app / episode / "db"

    def query(self, sql: str, *params: Any) -> list[dict[str, str | None]]:
        """Run one SELECT and return rows as dicts of strings (NULL -> None).

        Parameters are passed as MariaDB user variables (@p1, @p2, ...), so values
        are never spliced into the SQL text.
        """
        if not sql.lstrip().lower().startswith(("select", "with")):
            raise ValueError("checkers may only read")
        if self.cfg["client"] == "psql":
            return self._query_pg(sql, params)
        if self.cfg["client"] == "sqlite":
            return self._query_sqlite(sql, params)
        sets = "".join(f"SET @p{i} = {_literal(v)}; " for i, v in enumerate(params, 1))
        c = self.cfg
        res = subprocess.run(
            # --xml: every value escaped and NULL marked explicitly (xsi:nil), so values
            # holding newlines or tabs (agent-entered text) can't split or shift a row.
            ["docker", "exec", "-i", self.container, c["client"], f"-u{c['user']}",
             f"-p{c['password']}", "--xml", c["database"]],
            # String parameters take the connection collation; match the tables' so
            # comparisons with their columns don't fail on mixed collations.
            input=(f"SET SESSION TRANSACTION READ ONLY; "
                   f"SET NAMES utf8mb4 COLLATE {c['collation']}; {sets}{sql};"),
            capture_output=True, text=True, timeout=60)
        if res.returncode != 0:
            raise RuntimeError(f"query failed: {res.stderr.strip()}")
        return parse_mariadb_xml(res.stdout)


    def _query_pg(self, sql: str, params: tuple[Any, ...]) -> list[dict[str, str | None]]:
        """Postgres: parameters are psql variables, written :'p1', :'p2', ... in the SQL
        (psql quotes them as literals), so values are never spliced into the SQL text."""
        c = self.cfg
        # --csv: values with newlines, tabs or quotes come back quoted (parsed by csv).
        cmd = ["docker", "exec", "-i", self.container, "psql", "-X", "-q", "--csv",
               "-P", f"null={PG_NULL}", "-v", "ON_ERROR_STOP=1",
               "-U", c["user"], "-d", c["database"]]
        for i, v in enumerate(params, 1):
            cmd += ["-v", f"p{i}={'' if v is None else v}"]
        res = subprocess.run(cmd, input=f"SET default_transaction_read_only = on;\n{sql};\n",
                             capture_output=True, text=True, timeout=60)
        if res.returncode != 0:
            raise RuntimeError(f"query failed: {res.stderr.strip()}")
        return parse_pg_csv(res.stdout)


    def _query_sqlite(self, sql: str, params: tuple[Any, ...]) -> list[dict[str, str | None]]:
        """SQLite: copy the DB file with its WAL/SHM to a temp dir (a consistent snapshot of
        what the app has written) and query the copy read-only. Parameters use ?."""
        import sqlite3
        import tempfile
        name = self.cfg["file"]
        with tempfile.TemporaryDirectory() as tmp:
            for suffix in ("", "-wal", "-shm"):
                f = self.data_dir / f"{name}{suffix}"
                if subprocess.run(["sudo", "test", "-f", str(f)]).returncode == 0:
                    subprocess.run(["sudo", "cp", str(f), tmp], check=True)
            subprocess.run(["sudo", "chown", "-R", f"{os.getuid()}", tmp], check=True)
            con = sqlite3.connect(f"file:{tmp}/{name}?mode=ro", uri=True)
            try:
                cur = con.execute(sql, params)
                cols = [c[0] for c in cur.description or []]
                return [{k: (None if v is None else str(v)) for k, v in zip(cols, row)}
                        for row in cur.fetchall()]
            finally:
                con.close()


# psql prints NULL as this marker; a real value equal to it is vanishingly unlikely.
PG_NULL = "\\N<gb-null>"


def parse_pg_csv(out: str) -> list[dict[str, str | None]]:
    import csv
    import io
    rows = list(csv.reader(io.StringIO(out)))
    if not rows:
        return []
    cols = rows[0]
    return [{k: (None if v == PG_NULL else v) for k, v in zip(cols, row)} for row in rows[1:]]


def parse_mariadb_xml(out: str) -> list[dict[str, str | None]]:
    """mariadb --xml output: <resultset><row><field name=".." [xsi:nil="true"]>v</field>.
    The SET statements before the SELECT print empty resultsets; the last one is the query's."""
    import xml.etree.ElementTree as ET
    if not out.strip():
        return []
    # One XML document per statement; wrap them so they parse together.
    body = "".join(line for line in out.splitlines(keepends=True)
                   if not line.startswith("<?xml"))
    root = ET.fromstring(f"<all>{body}</all>")
    sets = root.findall("resultset")
    if not sets:
        return []
    nil = "{http://www.w3.org/2001/XMLSchema-instance}nil"
    return [{f.get("name"): (None if f.get(nil) == "true" else (f.text or ""))
             for f in row.findall("field")} for row in sets[-1].findall("row")]


def _literal(v: Any) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float)):
        return repr(v)
    # Plain literal so it takes the connection collation; escape \\ and ' (default sql_mode).
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def run_checker(checker_path: str | Path, db: EvalDB, answer: str | None = None) -> dict[str, Any]:
    """Load a checker (tasks/<id>/checker.py) and run its check(db). Errors are recorded, not raised.

    A checker for a task that asks the agent to report something may take a second
    parameter, check(db, answer): the agent's final message (the done tool's message), or
    None if it never finished. Other checkers take the DB only.
    """
    import inspect
    path = REPO_ROOT / checker_path
    try:
        spec = importlib.util.spec_from_file_location(f"checker_{path.stem}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        wants_answer = len(inspect.signature(mod.check).parameters) >= 2
        out = mod.check(db, answer) if wants_answer else mod.check(db)
        return {"passed": bool(out["passed"]), "details": out.get("details", {}), "error": None}
    except Exception as exc:  # noqa: BLE001 - a crashing checker is data, not a harness crash
        return {"passed": False, "details": {}, "error": f"{type(exc).__name__}: {exc}"}
