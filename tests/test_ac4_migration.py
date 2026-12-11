# -*- coding: utf-8 -*-
"""AC4：alembic upgrade / downgrade 往返成功，alembic check 无漂移"""
import os
import subprocess, sys
import pytest
from sqlalchemy import inspect, text

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TABLES = ["sales_space_units", "sales_workstations", "sales_leases",
          "sales_lease_workstations", "sales_space_holds"]


def _alembic(cmd, url):
    env = dict(os.environ, RENT_DB_URL=url)
    return subprocess.run([sys.executable, "-m", "alembic"] + cmd,
                          capture_output=True, cwd=ROOT, env=env,
                          encoding="utf-8", errors="replace", timeout=300)


def test_roundtrip_upgrade_downgrade_upgrade(db_url, eng):
    # 1) 降到底
    r = _alembic(["downgrade", "base"], db_url)
    assert r.returncode == 0, r.stderr[-800:]
    names = set(inspect(eng).get_table_names())
    left = [t for t in TABLES if t in names]
    assert left == [], "downgrade 后仍有业务表残留：%s" % left

    # 2) 升到 head
    r = _alembic(["upgrade", "head"], db_url)
    assert r.returncode == 0, r.stderr[-800:]
    names = set(inspect(eng).get_table_names())
    missing = [t for t in TABLES if t not in names]
    assert missing == [], "upgrade 后缺表：%s" % missing

    # 3) 再降再升，验证可重复
    assert _alembic(["downgrade", "base"], db_url).returncode == 0
    assert _alembic(["upgrade", "head"], db_url).returncode == 0
    assert set(TABLES) <= set(inspect(eng).get_table_names())


def test_alembic_version_at_head(db_url, eng):
    _alembic(["upgrade", "head"], db_url)
    with eng.connect() as c:
        v = c.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert v == "0001_space_units", v


def test_alembic_check_no_drift(db_url):
    _alembic(["upgrade", "head"], db_url)
    r = _alembic(["check"], db_url)
    assert r.returncode == 0, "alembic check 报漂移：%s" % (r.stdout + r.stderr)[-1200:]
    assert "No new upgrade operations detected" in (r.stdout + r.stderr), \
        (r.stdout + r.stderr)[-500:]


def test_exclude_constraint_exists(db_url, eng):
    """约束真的建在库里（不只看迁移代码）"""
    _alembic(["upgrade", "head"], db_url)
    with eng.connect() as c:
        row = c.execute(text("""
            SELECT pg_get_constraintdef(oid) FROM pg_constraint
             WHERE conname = 'ex_lw_no_overlap'
        """)).scalar()
    assert row, "库里找不到 ex_lw_no_overlap 约束"
    assert "EXCLUDE" in row.upper(), row
    assert "&&" in row, row
    assert "active" in row, row
