# -*- coding: utf-8 -*-
"""连接串与引擎的单一来源。
注意：SQLAlchemy 2 在只写 postgresql:// 时会优先挑 psycopg(3)，
而本环境只装了 psycopg2，因此统一强制 +psycopg2。"""
import os
from sqlalchemy import create_engine


def normalize(url):
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://"):]
    return url


def to_libpq(url):
    """去掉 SQLAlchemy 驱动前缀，供 psycopg2 直连使用"""
    for p in ("postgresql+psycopg2://", "postgres+psycopg2://"):
        if url.startswith(p):
            return "postgresql://" + url[len(p):]
    return url


def url_from_env(var="RENT_DB_URL"):
    u = os.environ.get(var)
    if not u:
        raise SystemExit("%s 未设置" % var)
    return normalize(u)


def make_engine(url=None, var="RENT_DB_URL"):
    return create_engine(normalize(url) if url else url_from_env(var), future=True)
