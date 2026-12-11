# -*- coding: utf-8 -*-
"""AC3：样例数据脚本执行后工位数不少于 200"""
import os, subprocess, sys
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


def test_seed_gives_at_least_200_workstations(db_url, eng):
    # 干净重建，保证从零跑得通
    assert _alembic(["downgrade", "base"], db_url).returncode == 0
    assert _alembic(["upgrade", "head"], db_url).returncode == 0

    env = dict(os.environ, RENT_DB_URL=db_url)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "seed.py")],
                       capture_output=True, cwd=ROOT, env=env,
                       encoding="utf-8", errors="replace", timeout=300)
    assert r.returncode == 0, r.stderr[-800:]
    assert "SEED" in r.stdout, r.stdout

    with eng.connect() as c:
        n_ws = c.execute(text("SELECT count(*) FROM sales_workstations")).scalar()
        n_unit = c.execute(text("SELECT count(*) FROM sales_space_units")).scalar()
        n_floor = c.execute(text("SELECT count(DISTINCT floor) FROM sales_space_units")).scalar()
    assert n_ws >= 200, "工位数 %d < 200" % n_ws
    assert n_unit == 30, "空间单元 %d != 30" % n_unit
    assert n_floor == 2, "楼层数 %d != 2" % n_floor
    print("SEED units=%d workstations=%d floors=%d" % (n_unit, n_ws, n_floor))


def test_seed_idempotent_guard(db_url, eng):
    """再跑一次会因唯一约束失败——这是期望行为，证明样例脚本不是盲插"""
    env = dict(os.environ, RENT_DB_URL=db_url)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "seed.py")],
                       capture_output=True, cwd=ROOT, env=env,
                       encoding="utf-8", errors="replace", timeout=300)
    assert r.returncode != 0, "重复执行样例脚本应当因唯一约束失败，实际成功"
