"""Index exact searches for the catalog number."""

from alembic import op

from db.migration_sql import execute_sql


revision = "0003"
down_revision = "0002"


def upgrade():
    execute_sql("0003_catalog_index.postgresql.sql")


def downgrade():
    op.drop_index("ix_releases_catalog_number", table_name="releases")
