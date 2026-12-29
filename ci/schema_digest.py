import argparse
import hashlib
from pathlib import Path

from pglast import parse_sql
from pglast.stream import RawStream

from sql_security import stripped_dump


SCHEMA_FLAGS = (
    "--schema-only", "--schema=public", "--exclude-table=public.alembic_version",
    "--no-owner", "--no-privileges", "--no-comments",
)


def digest(text):
    nodes = parse_sql(stripped_dump(text))
    canonical = "\n".join(RawStream()(node.stmt) for node in nodes)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dump", type=Path, nargs="+")
    args = parser.parse_args()
    actual = {path: digest(path.read_text(encoding="utf-8")) for path in args.dump}
    for path, value in actual.items():
        print(f"{value}  {path}")
    raise SystemExit(int(len(set(actual.values())) > 1))
