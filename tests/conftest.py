from contextlib import closing
import os
from pathlib import Path
import uuid

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "requirement(*ids): functional requirement IDs from the specification")


def pytest_collection_modifyitems(items):
    for item in items:
        ids = sorted({value for mark in item.iter_markers("requirement") for value in mark.args})
        if ids:
            item.user_properties.append(("requirements", ",".join(ids)))


@pytest.fixture(scope="session")
def module():
    if os.environ.get("MRM_TEST_SANDBOX") != str(Path.cwd()) or not (Path.cwd() / "app.py").is_file():
        pytest.fail("Run ci/run_tests.py to test an isolated application checkout")
    import app

    return app


@pytest.fixture
def mrm(module, monkeypatch, tmp_path):
    data = tmp_path / "data"
    uploads = tmp_path / "uploads"
    for key, value in {
        "DATA_DIR": data, "DB_PATH": data / "app.db", "COVERS_FOLDER": uploads / "covers",
        "AUDIO_FOLDER": uploads / "audio", "AVATARS_FOLDER": uploads / "avatars",
    }.items():
        monkeypatch.setattr(module, key, value)
    monkeypatch.setitem(module.app.config, "TESTING", True)

    dsn = os.environ.get("MRM_TEST_PG_DSN")
    if not dsn:
        module.init_db()
        yield module
        return

    import psycopg
    from psycopg import sql
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    info = conninfo_to_dict(dsn)
    assert info["dbname"] == "mrm_lab7" and info["host"] == "127.0.0.1"
    schema = sql.Identifier("case_" + uuid.uuid4().hex)
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        search_path = sql.SQL("-c search_path={}").format(schema).as_string()
        monkeypatch.setenv("DATABASE_URL", make_conninfo(dsn, options=search_path))
        try:
            module.init_db()
            yield module
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


@pytest.fixture
def client(mrm):
    return mrm.app.test_client()


@pytest.fixture
def rows(mrm):
    def read(query, *params):
        with closing(mrm.connect_db()) as db:
            return db.execute(query, params).fetchall()
    return read
