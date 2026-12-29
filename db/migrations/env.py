import os

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import make_url


if context.is_offline_mode():
    raise RuntimeError("Apply these migrations through a PostgreSQL connection")

url = make_url(os.environ["DATABASE_URL"])
if not url.drivername.startswith("postgres"):
    raise RuntimeError("DATABASE_URL must point to PostgreSQL")

engine = create_engine(url.set(drivername="postgresql+psycopg"), poolclass=pool.NullPool)
with engine.connect() as connection:
    context.configure(connection=connection, transactional_ddl=True)
    with context.begin_transaction():
        connection.exec_driver_sql("SELECT pg_advisory_xact_lock(7945123)")
        context.run_migrations()
