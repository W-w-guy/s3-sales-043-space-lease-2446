# -*- coding: utf-8 -*-
"""本地 PostgreSQL 起停（固定端口、CREATE_NO_WINDOW，绝不弹窗、绝不用 DETACHED）"""
import os, socket, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PGDATA = os.path.join(ROOT, "_pgdata2446")
PORT = 55495
BIN = r"E:\Python\python3.11\Lib\site-packages\pgserver\pginstall\bin"
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
URL = "postgresql://postgres@127.0.0.1:%d/postgres" % PORT


def port_open(p=PORT, host="127.0.0.1"):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((host, p)) == 0


def init_if_needed():
    if os.path.isdir(PGDATA) and os.path.exists(os.path.join(PGDATA, "PG_VERSION")):
        return False
    os.makedirs(PGDATA, exist_ok=True)
    r = subprocess.run([os.path.join(BIN, "initdb.exe"), "-D", PGDATA, "-U", "postgres",
                        "-E", "UTF8", "--locale=C"],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace",
                       creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise SystemExit("initdb 失败：%s" % (r.stderr or r.stdout)[-500:])
    return True


def start():
    init_if_needed()
    if port_open():
        print("PG already listening on %d" % PORT)
        return None
    log = open(os.path.join(ROOT, "_pg.log"), "ab")
    p = subprocess.Popen([os.path.join(BIN, "postgres.exe"), "-D", PGDATA,
                          "-h", "127.0.0.1", "-p", str(PORT)],
                         stdout=log, stderr=log, creationflags=NO_WINDOW)
    for _ in range(60):
        if port_open():
            print("PG started pid=%d port=%d" % (p.pid, PORT))
            return p
        time.sleep(0.5)
    raise SystemExit("PG 启动超时，见 _pg.log")


def stop():
    for name in ("postgres.exe",):
        subprocess.run(["taskkill", "/F", "/IM", name, "/T"],
                       capture_output=True, creationflags=NO_WINDOW)
    print("stop requested")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "start"
    if cmd == "start":
        start()
    elif cmd == "stop":
        stop()
    elif cmd == "url":
        print(URL)
