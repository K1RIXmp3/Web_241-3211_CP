import argparse
import os
from pathlib import Path
import re

from pglast import ast, parse_sql
from pglast.parser import ParseError
import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError


GUARD = re.compile(r"^\\(?:un)?restrict [A-Za-z0-9]+[ \t]*$")
EXCLUDED = {".git", ".venv", ".venv-static", ".venv-tests", "__pycache__", "data", "uploads", "test-results"}


def stripped_dump(text):
    return "\n".join(line for line in text.splitlines() if not GUARD.fullmatch(line))


def postgres_findings(text):
    for raw in parse_sql(stripped_dump(text)):
        statement = raw.stmt
        if isinstance(statement, ast.GrantStmt) and statement.is_grant and any(
            role.roletype.name == "ROLESPEC_PUBLIC" for role in statement.grantees or ()
        ):
            yield "PG001: GRANT to PUBLIC"
        if isinstance(statement, ast.AlterTableStmt) and any(
            command.subtype.name == "AT_DisableRowSecurity" for command in statement.cmds or ()
        ):
            yield "PG002: disabling row-level security"
        if isinstance(statement, ast.CopyStmt) and (statement.is_program or statement.filename is not None):
            yield "PG003: COPY with a server-side filename or external program"
        if isinstance(statement, (ast.CreateRoleStmt, ast.AlterRoleStmt)) and any(
            option.defname in {"superuser", "bypassrls"} and getattr(option.arg, "boolval", True)
            for option in statement.options or ()
        ):
            yield "PG004: creating or changing privileged role attributes"


def sqlite_findings(text):
    for statement in sqlglot.parse(text, read="sqlite"):
        if statement is not None and not isinstance(statement, exp.Create):
            yield "SQ001: SQLite bootstrap accepts only CREATE statements"


def scan(path):
    source = path.read_text(encoding="utf-8-sig")
    check = sqlite_findings if path.name == "schema.sql" else postgres_findings
    try:
        return list(check(source))
    except (ParseError, SqlglotError) as error:
        return [f"SQL parse error: {error}"]


def sql_files(root):
    if root.is_file():
        yield root
        return
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(set(dirs) - EXCLUDED)
        for name in sorted(names):
            if name.endswith(".sql"):
                yield Path(folder) / name


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    files = list(sql_files(args.root))
    if not files:
        parser.error("No SQL files found")
    count = 0
    for path in files:
        issues = scan(path)
        count += len(issues)
        for issue in issues:
            print(f"{path}: {issue}")
    print(f"SQL security: {len(files)} file(s), {count} blocking finding(s)")
    raise SystemExit(int(bool(count)))
