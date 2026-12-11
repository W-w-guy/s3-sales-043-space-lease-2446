# -*- coding: utf-8 -*-
"""测试库隔离：每次 session 在同一个 PG 实例里重建一个独立 database，
避免与同实例上其它项目的表互相污染（alembic check 会比对整个 schema）。"""
import os, sys
import pytest
from sqlalchemy import text

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.db import make_engine, normalize, to_libpq   # noqa: E402

BASE_URL = os.environ.get("RENT_DB_URL", "postgresql://postgres@127.0.0.1:55495/postgres")
TEST_DB = "rent2446_test"


def _with_db(url, db):
    """把连接串里的库名换掉"""
    head, _, _tail = url.rpartition("/")
    return "%s/%s" % (head, db)


@pytest.fixture(scope="session")
def db_url():
    import psycopg2
    admin = psycopg2.connect(to_libpq(normalize(BASE_URL)))
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = %s AND pid <> pg_backend_pid()", (TEST_DB,))
        cur.execute('DROP DATABASE IF EXISTS "%s"' % TEST_DB)
        cur.execute('CREATE DATABASE "%s"' % TEST_DB)
    admin.close()
    url = _with_db(BASE_URL, TEST_DB)
    # 建库后立刻迁移，保证任何单文件单跑时表都已就绪
    import subprocess
    r = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"],
                       capture_output=True, cwd=ROOT,
                       env=dict(os.environ, RENT_DB_URL=url),
                       encoding="utf-8", errors="replace", timeout=300)
    if r.returncode != 0:
        raise SystemExit("建库后 alembic upgrade 失败：%s" % (r.stderr or r.stdout)[-800:])
    return url


@pytest.fixture(scope="session")
def eng(db_url):
    e = make_engine(db_url)
    yield e
    e.dispose()


@pytest.fixture()
def conn(eng):
    """每个用例一个事务，结束回滚——不污染后续用例"""
    with eng.connect() as c:
        tx = c.begin()
        try:
            yield c
        finally:
            tx.rollback()
