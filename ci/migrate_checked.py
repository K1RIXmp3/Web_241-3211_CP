import argparse
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from alembic import command
from alembic.config import Config
import psycopg

from schema_digest import SCHEMA_FLAGS, digest


def current_revision():
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        return db.execute("SELECT version_num FROM alembic_version").fetchone()[0]


def dump_digest(executable):
    dump = subprocess.check_output([executable, *SCHEMA_FLAGS], encoding="utf-8")
    return digest(dump)


def save_backup(folder, pg_dump, pg_restore):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    with tempfile.NamedTemporaryFile(prefix=".mrm-before-", dir=folder, delete=False) as archive:
        temporary = Path(archive.name)
        try:
            subprocess.run([pg_dump, "--format=custom"], stdout=archive, check=True)
            archive.flush()
            archive.seek(0)
            subprocess.run([pg_restore, "--list"], stdin=archive, stdout=subprocess.DEVNULL, check=True)
            archive.seek(0)
            checksum = hashlib.file_digest(archive, "sha256").hexdigest()
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    destination = folder / f"mrm-before-{stamp}.dump"
    temporary.replace(destination)
    print(f"Verified backup: {destination.name} | {destination.stat().st_size} bytes | SHA-256 {checksum}", flush=True)
    return destination


def migrate(args):
    expected_before = digest(args.before.read_text(encoding="utf-8"))
    expected_after = digest(args.after.read_text(encoding="utf-8"))
    found = dump_digest(args.pg_dump)
    revision = current_revision()
    print(f"Target before: revision {revision}; schema SHA-256 {found}", flush=True)
    if found == expected_after and revision == args.to_revision:
        print("Target is already at the expected revision and schema")
        return 0
    if found != expected_before or revision != args.from_revision:
        print("Refusing migration: current schema or revision differs from the verified baseline")
        return 1
    if args.backup_dir:
        save_backup(args.backup_dir, args.pg_dump, args.pg_restore)
    command.upgrade(Config(args.alembic), args.to_revision)
    revision = current_revision()
    found = dump_digest(args.pg_dump)
    print(f"Target after: revision {revision}; schema SHA-256 {found}")
    if found != expected_after or revision != args.to_revision:
        print("Schema does not match the verified upstream result")
        return 1
    print("Schema matches the verified upstream result")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--from-revision", required=True)
    parser.add_argument("--to-revision", required=True)
    parser.add_argument("--pg-dump", default="pg_dump")
    parser.add_argument("--pg-restore", default="pg_restore")
    parser.add_argument("--alembic", default="db/alembic.ini")
    parser.add_argument("--backup-dir", type=Path)
    raise SystemExit(migrate(parser.parse_args()))
