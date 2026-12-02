"""Optional isolated PostgreSQL run; never reuses an application database."""

import os
import uuid

import pytest


@pytest.fixture(autouse=True)
def isolated_postgres(monkeypatch):
    url = os.environ.get("AYLLIN_TEST_POSTGRES_URL")
    if not url:
        yield
        return
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    if not conninfo_to_dict(url).get("dbname", "").endswith("_test"):
        raise ValueError("PostgreSQL tests require a dedicated database ending in _test.")
    name = "ayllin_test_" + uuid.uuid4().hex
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    monkeypatch.setenv("AYLLIN_DATABASE_URL", make_conninfo(url, dbname=name))
    try:
        yield
    finally:
        with psycopg.connect(url, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
