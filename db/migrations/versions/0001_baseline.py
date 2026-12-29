"""Baseline for the six application tables."""

from db.migration_sql import execute_sql


revision = "0001"
down_revision = None


def upgrade():
    execute_sql("0001_baseline.postgresql.sql")


def downgrade():
    raise RuntimeError("Restore a verified backup to remove the application schema")
