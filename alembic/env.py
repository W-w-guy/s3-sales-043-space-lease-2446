# -*- coding: utf-8 -*-
import os, sys
from logging.config import fileConfig
from alembic import context
from sqlalchemy import engine_from_config, pool

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from app.models import Base  # noqa: E402
from app.db import normalize  # noqa: E402

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _url():
    """连接串只从环境变量读（工单：配置与密钥只从环境变量）"""
    u = os.environ.get("RENT_DB_URL")
    if not u:
        raise SystemExit("RENT_DB_URL 未设置")
    return normalize(u)


def run_migrations_offline():
    context.configure(url=_url(), target_metadata=target_metadata,
                      literal_binds=True, compare_type=True,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    sec = config.get_section(config.config_ini_section) or {}
    sec["sqlalchemy.url"] = _url()
    eng = engine_from_config(sec, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with eng.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata,
                          compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
