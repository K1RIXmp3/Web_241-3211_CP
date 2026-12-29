"""Add the optional release catalog number."""

from db.migration_sql import execute_sql


revision = "0002"
down_revision = "0001"


def upgrade():
    execute_sql("0002_catalog_number.postgresql.sql")


def downgrade():
    raise RuntimeError("Restore a verified backup to remove the catalog number and its data")
