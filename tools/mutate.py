# -*- coding: utf-8 -*-
"""变异测试：改坏交付件，断言测试必须变红。
全程在临时副本里做，交付树只读。"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)   # tools/ 的上一级才是交付根
URL = os.environ.get("RENT_DB_URL", "")

MUT = [
    ("M1", "alembic/versions/0001_space_units.py",
     "        ) WHERE (status = 'active')",
     "        ) WHERE (true)", "EXCLUDE 失去 active 过滤（终止后仍被拦）"),
    ("M2", "alembic/versions/0001_space_units.py",
     "            daterange(start_date, end_date, '[]') WITH &&",
     "            daterange(start_date, end_date, '[]') WITH <<",
     "重叠判断从相交改成严格包含"),
    ("M3", "alembic/versions/0001_space_units.py",
     "    op.execute(\"CREATE EXTENSION IF NOT EXISTS btree_gist\")",
     "    pass", "不建 btree_gist（EXCLUDE 应失败）"),
    ("M4", "scripts/seed.py", "WS_PER_UNIT = 7", "WS_PER_UNIT = 6", "每单元工位从 7 改成 6（总数不足 200）"),
    ("M5", "alembic/versions/0001_space_units.py",
     "        CREATE OR REPLACE FUNCTION sync_lw_status() RETURNS trigger AS $$",
     "        CREATE OR REPLACE FUNCTION sync_lw_status() RETURNS trigger AS $$ BEGIN RETURN NEW; END; $$ LANGUAGE plpgsql; DO $$ BEGIN END; $$; --",
     "状态同步触发器失效（终止后工位行仍 active）"),
    ("M6", "alembic/versions/0001_space_units.py",
     "    op.drop_table(\"sales_space_holds\")",
     "    pass", "downgrade 不删 holds 表（往返应失败）"),
    ("M7", "alembic/versions/0001_space_units.py",
     "        sa.UniqueConstraint(\"site_id\", \"building\", \"floor\", \"unit_no\", name=\"uq_space_unit\"),",
     "        sa.UniqueConstraint(\"site_id\", \"building\", \"floor\", name=\"uq_space_unit\"),",
     "单元唯一键少了 unit_no（同层能插重号）"),
]


def run_tests(root):
    env = dict(os.environ, RENT_DB_URL=URL)
    return subprocess.run([sys.executable, "-m", "pytest", "-v", "--no-header",
                           "-p", "no:cacheprovider", "-o", "addopts="],
                          capture_output=True, cwd=root, env=env, encoding="utf-8",
                          errors="replace", timeout=900)


def main():
    if not URL:
        raise SystemExit("RENT_DB_URL 未设置")
    caught = missed = invalid = 0
    for mid, rel, old, new, desc in MUT:
        tmp = tempfile.mkdtemp(prefix="mut2446_")
        for d in ("app", "alembic", "scripts", "tests"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d))
        for f in ("alembic.ini", "pytest.ini"):
            shutil.copy(os.path.join(ROOT, f), os.path.join(tmp, f))
        p = os.path.join(tmp, rel)
        src = open(p, encoding="utf-8").read()
        if old not in src:
            print("[INVALID] %s %s 锚点未命中：%r" % (mid, desc, old[:60]))
            invalid += 1
            continue
        open(p, "w", encoding="utf-8", newline="\n").write(src.replace(old, new, 1))
        r = run_tests(tmp)
        fails = [x for x in r.stdout.splitlines() if " FAILED" in x or " ERROR" in x]
        if r.returncode != 0 and fails:
            print("[CAUGHT] %s %s -> 测试正确地变红了（%d 条失败）" % (mid, desc, len(fails)))
            caught += 1
        elif r.returncode != 0:
            print("[WEAK] %s %s -> 非零退出但无用例级失败" % (mid, desc))
            missed += 1
        else:
            print("[MISSED] %s %s -> 测试仍全绿" % (mid, desc))
            missed += 1
    print("\nMUTATION SUMMARY: CAUGHT %d / MISSED %d / INVALID %d（共 %d）"
          % (caught, missed, invalid, len(MUT)))
    return 0 if (missed == 0 and invalid == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
