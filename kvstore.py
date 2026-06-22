"""
kvstore.py — one storage layer for analyses / tasks / costs.

If a DATABASE_URL is provided (Streamlit Cloud Secrets or env), data is kept in a
Postgres table `kv_store` and therefore SURVIVES restarts, sleeps and re-logins.
If no DATABASE_URL is set, it falls back to local JSON files beside this module
(perfect for the Mac dev environment — unchanged behaviour).

Get a free Postgres URL at neon.tech or supabase.com, then add to Secrets:
    DATABASE_URL = "postgresql://USER:PASSWORD@HOST/DB?sslmode=require"
"""

import os
import json

_DIR = os.path.dirname(os.path.abspath(__file__))
_engine = None
_engine_tried = False


def _secret(key):
    try:
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return os.environ.get(key)


def _db_url():
    u = _secret("DATABASE_URL")
    if not u:
        return None
    if u.startswith("postgres://"):
        u = u.replace("postgres://", "postgresql+psycopg://", 1)
    elif u.startswith("postgresql://"):
        u = u.replace("postgresql://", "postgresql+psycopg://", 1)
    return u


def _engine_or_none():
    global _engine, _engine_tried
    if _engine_tried:
        return _engine
    _engine_tried = True
    url = _db_url()
    if not url:
        return None
    try:
        from sqlalchemy import create_engine, text
        eng = create_engine(url, pool_pre_ping=True)
        with eng.begin() as c:
            c.execute(text(
                "CREATE TABLE IF NOT EXISTS kv_store ("
                "k TEXT PRIMARY KEY, v JSONB NOT NULL, "
                "updated_at TIMESTAMPTZ DEFAULT now())"))
        _engine = eng
    except Exception:
        _engine = None
    return _engine


def backend() -> str:
    return "database" if _engine_or_none() is not None else "local-json"


def _local_path(name):
    return os.path.join(_DIR, f"{name}.json")


def load(name, default):
    eng = _engine_or_none()
    if eng is not None:
        try:
            from sqlalchemy import text
            with eng.connect() as c:
                row = c.execute(text("SELECT v FROM kv_store WHERE k=:k"),
                                {"k": name}).fetchone()
            if row and row[0] is not None:
                v = row[0]
                return json.loads(v) if isinstance(v, str) else v
            return default
        except Exception:
            pass
    try:
        with open(_local_path(name), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save(name, obj) -> bool:
    eng = _engine_or_none()
    if eng is not None:
        try:
            from sqlalchemy import text
            with eng.begin() as c:
                c.execute(text(
                    "INSERT INTO kv_store (k, v, updated_at) "
                    "VALUES (:k, CAST(:v AS JSONB), now()) "
                    "ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v, updated_at=now()"),
                    {"k": name, "v": json.dumps(obj, ensure_ascii=False)})
            return True
        except Exception:
            pass
    try:
        with open(_local_path(name), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False
