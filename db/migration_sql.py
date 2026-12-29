from pathlib import Path

from alembic import op
from pglast import split


def execute_sql(filename):
    script = Path(__file__).parent / "migrations" / "sql" / filename
    for statement in split(script.read_text(encoding="utf-8")):
        op.get_bind().exec_driver_sql(statement)
