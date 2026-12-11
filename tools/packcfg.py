# -*- coding: utf-8 -*-
"""打包与扫描共用的排除清单——唯一定义处。

make_zip.py 与 pii_scan.py 都从这里 import，不要各写一份：两份一定漂移，
表现为「zip 里多出未进校验和的文件」或「扫描数把不该扫的算进去」。
report/ 进 zip 供人看但不进 SHA256SUMS：那几份日志每次复核都会被覆写，
列进校验和会让买家跑一遍测试就 mismatch。
"""
SKIP_DIRS = ("__pycache__", ".pytest_cache", "_pgdata2446", "_pgsock", ".git", "dist")
SKIP_EXT = (".zip", ".bak", ".pyc", ".pyo")
KEEP_NAMES = ("__init__.py", "__main__.py")
TMP_PREFIX = "_"
SUMS_SKIP_DIRS = ("report",)
SUMS_NAME = "SHA256SUMS"
SCAN_EXT = (".py", ".md", ".txt", ".ini", ".mako", ".csv", ".json", ".log", ".html", ".yml")
SCAN_SKIP_FILES = ("SHA256SUMS", "pii_scan.py", "packcfg.py")
