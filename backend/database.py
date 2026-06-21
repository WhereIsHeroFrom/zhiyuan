"""
数据库抽象层 — 默认 SQLite（零安装），可通过 .env 切换到 MySQL。
"""

import os
import json
import sqlite3
import threading
from pathlib import Path
from dotenv import load_dotenv

_env_path = Path(__file__).parent / ".env"
if _env_path.exists():
    load_dotenv(dotenv_path=_env_path)

DB_TYPE = os.getenv("DB_TYPE", "sqlite")  # sqlite | mysql

# ── SQLite ─────────────────────────────────────────────────────────────────
SQLITE_PATH = Path(__file__).parent / os.getenv("SQLITE_PATH", "zhiyuan.db")

# ── MySQL ──────────────────────────────────────────────────────────────────
MYSQL_CONFIG = {
    "host":     os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port":     int(os.getenv("MYSQL_PORT", "3306")),
    "user":     os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "zhiyuan"),
}

_pool = None
_pool_lock = threading.Lock()


# ═══════════════════════════════════════════════════════════════════════════
#  建表
# ═══════════════════════════════════════════════════════════════════════════

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      VARCHAR(64)  NOT NULL UNIQUE,
    email         VARCHAR(128) NOT NULL UNIQUE,
    password_hash VARCHAR(256) NOT NULL,
    created_at    TIMESTAMP    DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_profiles (
    user_id       INTEGER PRIMARY KEY,
    province      VARCHAR(16)  DEFAULT '',
    score         INTEGER      DEFAULT 0,
    rank          INTEGER      DEFAULT 0,
    subjects      TEXT         DEFAULT '[]',
    preferences   TEXT         DEFAULT '{}',
    updated_at    TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS user_plans (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL,
    plan_data     TEXT    NOT NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
"""

_MYSQL_SCHEMA = _SCHEMA.replace("AUTOINCREMENT", "AUTO_INCREMENT")


def init_db():
    """建表 + 建立连接池。启动时调用一次。"""
    if DB_TYPE == "mysql":
        _init_mysql()
    else:
        _init_sqlite()
    print(f"[db] 数据库已就绪 | type={DB_TYPE}")


def _init_sqlite():
    SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _get_sqlite_conn() as conn:
        conn.executescript(_SCHEMA)


def _init_mysql():
    import mysql.connector
    from mysql.connector import pooling
    global _pool
    _pool = pooling.MySQLConnectionPool(
        pool_name="zhiyuan_pool",
        pool_size=5,
        **MYSQL_CONFIG,
    )
    conn = _pool.get_connection()
    try:
        cursor = conn.cursor()
        for stmt in _MYSQL_SCHEMA.split(";"):
            stmt = stmt.strip()
            if stmt:
                cursor.execute(stmt)
        conn.commit()
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════════════════
#  连接获取
# ═══════════════════════════════════════════════════════════════════════════

def _get_sqlite_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(SQLITE_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _get_mysql_conn():
    return _pool.get_connection()


# ═══════════════════════════════════════════════════════════════════════════
#  公共查询 API
# ═══════════════════════════════════════════════════════════════════════════

def execute(sql: str, params: tuple = ()):
    """执行写操作，返回 lastrowid。"""
    if DB_TYPE == "mysql":
        return _mysql_write(sql, params)
    else:
        return _sqlite_write(sql, params)


def fetchone(sql: str, params: tuple = ()) -> dict | None:
    """查一行，返回 dict 或 None。"""
    if DB_TYPE == "mysql":
        return _mysql_read(sql, params, one=True)
    else:
        return _sqlite_read(sql, params, one=True)


def fetchall(sql: str, params: tuple = ()) -> list[dict]:
    """查所有行，返回 list[dict]。"""
    if DB_TYPE == "mysql":
        return _mysql_read(sql, params, one=False)
    else:
        return _sqlite_read(sql, params, one=False)


def execute_json_insert(sql: str, params: tuple = ()):
    """插入含 JSON 字段的行（SQLite 自动序列化）。"""
    return execute(sql, params)


# ── SQLite 实现 ─────────────────────────────────────────────────────────────

def _sqlite_write(sql: str, params: tuple = ()):
    with _get_sqlite_conn() as conn:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid


def _sqlite_read(sql: str, params: tuple = (), one: bool = False):
    with _get_sqlite_conn() as conn:
        cur = conn.execute(sql, params)
        if one:
            row = cur.fetchone()
            return dict(row) if row else None
        return [dict(r) for r in cur.fetchall()]


# ── MySQL 实现 ──────────────────────────────────────────────────────────────

def _mysql_write(sql: str, params: tuple = ()):
    sql = _adapt_sql(sql)
    conn = _get_mysql_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def _mysql_read(sql: str, params: tuple = (), one: bool = False):
    sql = _adapt_sql(sql)
    conn = _get_mysql_conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        if one:
            return cur.fetchone()
        return cur.fetchall()
    finally:
        conn.close()


def _adapt_sql(sql: str) -> str:
    """SQLite → MySQL 语法适配。"""
    return sql.replace("AUTOINCREMENT", "AUTO_INCREMENT")
