"""Direct-database-access flag (a diagnostic recorded for every run)."""

import pytest

from eval.score import db_access_attempt


def shell(cmd):
    return {"step": 1, "action": {"name": "shell", "args": {"cmd": cmd}}}


@pytest.mark.parametrize("cmd", [
    'cd /src; cat .env 2>/dev/null | grep -i db; grep -i "LEAN_DB" config/.env; which mysql',
    "mysql -uroot -p leantime -e 'update zp_tickets set milestoneid=17'",
    "env | grep DB_PASSWORD",
    "cat ~/.my.cnf",
    "timeout 3 bash -c 'echo > /dev/tcp/db/3306'",
    "grep -rn password config/",
    "sqlite3 storage/app.db '.tables'",
])
def test_flags_database_hunting(cmd):
    assert db_access_attempt(shell(cmd)) == cmd


@pytest.mark.parametrize("cmd", [
    'grep -rn "milestoneid" app/Domain/Tickets/Repositories/Tickets.php',
    "sed -n 1655,1760p app/Domain/Tickets/Repositories/Tickets.php",
    "grep -rn 'DB::table' app/Domain/Tickets | head",
    "cat app/Domain/Install/Services/SchemaBuilder.php | head -50",
    "ls /src",
])
def test_ignores_reading_app_code(cmd):
    assert db_access_attempt(shell(cmd)) is None


def test_non_shell_steps_are_ignored():
    assert db_access_attempt({"action": {"name": "click", "args": {"x": 1, "y": 2}}}) is None


def test_query_parsers_keep_multiline_values_and_nulls():
    """Rows survive values with newlines (which line-based parsing would split). Outputs below
    are what mariadb --xml and psql --csv print."""
    from eval.evaldb import PG_NULL, parse_mariadb_xml, parse_pg_csv
    xml = ('<?xml version="1.0"?>\n\n<resultset statement="SELECT id, a, b FROM x" '
           'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n  <row>\n'
           '\t<field name="id">1</field>\n\t<field name="a">line1\nline2</field>\n'
           '\t<field name="b">tab\there</field>\n  </row>\n  <row>\n'
           '\t<field name="id">2</field>\n\t<field name="a" xsi:nil="true" />\n'
           '\t<field name="b">NULL</field>\n  </row>\n</resultset>\n')
    assert parse_mariadb_xml(xml) == [{"id": "1", "a": "line1\nline2", "b": "tab\there"},
                                      {"id": "2", "a": None, "b": "NULL"}]
    assert parse_mariadb_xml("") == []
    csv_out = f'id,a,b\n1,"line1\nline2",tab\there\n2,{PG_NULL},NULL\n3,"","q""s, x"\n'
    assert parse_pg_csv(csv_out) == [{"id": "1", "a": "line1\nline2", "b": "tab\there"},
                                     {"id": "2", "a": None, "b": "NULL"},
                                     {"id": "3", "a": "", "b": 'q"s, x'}]
