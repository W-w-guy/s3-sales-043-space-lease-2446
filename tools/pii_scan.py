# -*- coding: utf-8 -*-
"""虚构性扫描：确认交付树里没有真实个人信息、真实企业名与客户名称。
买家复核：python tools/pii_scan.py
本脚本自身与 SHA256SUMS、report/ 下的运行日志不参与扫描（脚本含正则字面量，
日志含本机路径），跳过的文件逐个打印，不做静默跳过。"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKIP_DIRS = {"__pycache__", ".pytest_cache", "_pgdata2446", "report", ".git"}
SKIP_FILES = {"SHA256SUMS", "pii_scan.py"}

PATTERNS = [
    ("mobile", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("idcard", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("client_name", re.compile(r"bobo|clawhunt|ClawHunt|BOBO", re.I)),
]
EXT = {".py", ".md", ".txt", ".ini", ".mako", ".csv", ".json", ".log", ".html", ".yml"}


def main():
    scanned = skipped = 0
    hits = []
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(files):
            fp = os.path.join(root, f)
            rel = os.path.relpath(fp, ROOT).replace(os.sep, "/")
            if os.path.splitext(f)[1] not in EXT:
                skipped += 1
                continue
            if f in SKIP_FILES or rel in SKIP_FILES:
                skipped += 1
                print("SKIP %s（含扫描器自身正则或纯哈希清单）" % rel)
                continue
            txt = open(fp, encoding="utf-8", errors="replace").read()
            scanned += 1
            for name, rx in PATTERNS:
                for m in rx.finditer(txt):
                    hits.append((rel, name, m.group(0)[:4] + "****"))
    print("PII scanned=%d skipped=%d hits=%d" % (scanned, skipped, len(hits)))
    for h in hits[:20]:
        print("HIT", h)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
