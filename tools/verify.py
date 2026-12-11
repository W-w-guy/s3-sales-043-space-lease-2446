# -*- coding: utf-8 -*-
"""逐条 AC 断言器：连真 PostgreSQL，跑迁移与样例数据，打印带实测值的 [PASS]/[FAIL]。
买家复核：python tools/verify.py
任何一条失败即非零退出；断言器自身崩溃也非零退出。
"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from sqlalchemy import create_engine, text

URL = os.environ.get("RENT_DB_URL", "postgresql://postgres@127.0.0.1:55495/postgres")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from app.db import normalize, to_libpq  # noqa

OUT = []


def chk(tag, name, cond, detail=""):
    OUT.append(bool(cond))
    print("[%s] [%s] %s %s" % ("PASS" if cond else "FAIL", tag, name, detail))


def _libpq(url):
    try:
        sys.path.insert(0, ROOT)
        from app.db import normalize, to_libpq
        return to_libpq(normalize(url))
    except Exception:
        return url


def _db():
    db = "rent2446_verify"
    import psycopg2
    head, _, _ = URL.rpartition("/")
    adm = psycopg2.connect(_libpq("%s/postgres" % head))
    adm.autocommit = True
    with adm.cursor() as c:
        c.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=%s AND pid<>pg_backend_pid()", (db,))
        c.execute('DROP DATABASE IF EXISTS "%s"' % db)
        c.execute('CREATE DATABASE "%s"' % db)
    adm.close()
    url = "%s/%s" % (head, db)
    r = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, RENT_DB_URL=url))
    if r.returncode != 0:
        print("[FAIL] alembic upgrade 失败：%s" % (r.stderr or r.stdout)[-400:])
        sys.exit(2)
    return create_engine("postgresql+psycopg2://" + url.split("://", 1)[1], future=True), url


def main():
    eng, VURL = _db()
    with eng.connect() as c:
        ver = c.execute(text("SHOW server_version")).scalar()
        ext = c.execute(text("SELECT extname FROM pg_extension WHERE extname='btree_gist'")).scalar()
        con = c.execute(text("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname='ex_lw_no_overlap'")).scalar()
        ntab = c.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_name LIKE 'sales_%'")).scalar()
        trg = c.execute(text("SELECT count(*) FROM pg_trigger WHERE tgname='trg_lease_status_sync'")).scalar()
    chk("环境", "V01 连的是真 PostgreSQL 且版本 >= 16", ver.startswith("16"), "PG %s" % ver)
    chk("环境", "V02 btree_gist 扩展已启用（EXCLUDE 的前提）", ext == "btree_gist", "extname=%s" % ext)
    chk("环境", "V03 工单点名的 5 张业务表全部由迁移建出", ntab == 5, "sales_%% 表数=%s（须 5）" % ntab)
    chk("AC1", "V04 EXCLUDE 约束按 workstation_id 相等 + daterange 重叠 + 仅 active 生效",
        bool(con) and "workstation_id WITH =" in con
        and "daterange(start_date, end_date, '[]'" in con and "WITH &&" in con
        and "'active'" in con,
        "约束定义=%s" % (con or "")[:170])
    chk("AC2", "V05 租约状态变更会同步到工位行（触发器存在，否则 terminated 仍被拦）",
        trg == 1, "trg_lease_status_sync 数=%s（须 1）" % trg)
    # 样例数据
    r = subprocess.run([sys.executable, os.path.join("scripts", "seed.py")], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, RENT_DB_URL=VURL))
    seed_ok = r.returncode == 0
    with eng.connect() as c:
        units = c.execute(text("SELECT count(*) FROM sales_space_units")).scalar()
        ws = c.execute(text("SELECT count(*) FROM sales_workstations")).scalar()
        bf = c.execute(text("SELECT count(DISTINCT (building, floor)) FROM sales_space_units")).scalar()
        mx = c.execute(text("SELECT max(workstation_count) FROM sales_space_units")).scalar()
        tot = c.execute(text("SELECT sum(workstation_count) FROM sales_space_units")).scalar()
    chk("AC3", "V06 样例数据脚本执行成功", seed_ok, "seed.py rc=%d" % r.returncode)
    chk("AC3", "V07 工位数不少于 200（工单硬指标）", ws is not None and ws >= 200, "sales_workstations 实测=%s（阈值 >=200）" % ws)
    chk("AC3", "V08 空间单元恰 30 个、楼层组合恰 2 个（工单点名 2 楼层 30 单元）",
        units == 30 and bf == 2, "单元=%s（须 30）楼层组合=%s（须 2）" % (units, bf))
    chk("AC3", "V09 单元声明的 workstation_count 之和与实际工位数一致（反证：不是只灌够数就对不上）",
        tot == ws, "sum(workstation_count)=%s 实际行数=%s max/单元=%s" % (tot, ws, mx))
    # AC4 迁移往返
    env = dict(os.environ, RENT_DB_URL=VURL)
    def alembic(*a):
        return subprocess.run([sys.executable, "-m", "alembic"] + list(a), cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    d1 = alembic("downgrade", "base")
    with eng.connect() as c:
        left = c.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_name LIKE 'sales_%'")).scalar()
    u1 = alembic("upgrade", "head")
    with eng.connect() as c:
        back = c.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_name LIKE 'sales_%'")).scalar()
        cur = c.execute(text("SELECT version_num FROM alembic_version")).scalar()
    chk("AC4", "V10 downgrade 到 base 成功且 5 张业务表全被删除", d1.returncode == 0 and left == 0,
        "downgrade rc=%d 残留 sales_* 表=%s（须 0）" % (d1.returncode, left))
    chk("AC4", "V11 再 upgrade head 成功，5 张表重建、版本号回到 head", u1.returncode == 0 and back == 5 and cur == "0001_space_units",
        "upgrade rc=%d 表数=%s alembic_version=%s" % (u1.returncode, back, cur))
    ck = alembic("check")
    out = (ck.stdout or "") + (ck.stderr or "")
    chk("AC4", "V12 alembic check 无漂移（模型与迁移一致）", ck.returncode == 0,
        "check rc=%d 输出=%s" % (ck.returncode, out.strip().splitlines()[-1][:120] if out.strip() else "(空=无差异)"))
    bad = OUT.count(False)
    print("\nSUMMARY %d/%d PASS" % (len(OUT) - bad, len(OUT)))
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:
        import traceback; traceback.print_exc()
        print("[FAIL] 断言器异常 %s: %s" % (type(e).__name__, e))
        sys.exit(2)
