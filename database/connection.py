"""Database connection management for BuildConnect (Local XAMPP & Cloud MySQL)."""

from __future__ import annotations

import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector import pooling

_POOL: Optional[pooling.MySQLConnectionPool] = None
_POOL_SIGNATURE: Optional[tuple] = None
_CA_PEM_TEMP_FILE: Optional[str] = None
_TEST_CONNECTION_FACTORY: Optional[Callable[[], Any]] = None
_ACTIVE_BACKEND_MODE: str = "mysql"


def set_test_connection_factory(factory: Optional[Callable[[], Any]]) -> None:
    """Register an isolated connection factory for automated tests."""
    global _TEST_CONNECTION_FACTORY
    _TEST_CONNECTION_FACTORY = factory


def _read_streamlit_secrets() -> dict:
    try:
        import streamlit as st

        if hasattr(st, "secrets") and "database" in st.secrets:
            return dict(st.secrets["database"])
    except Exception:
        pass
    return {}


def _read_app_secrets() -> dict:
    try:
        import streamlit as st

        if hasattr(st, "secrets") and "app" in st.secrets:
            return dict(st.secrets["app"])
    except Exception:
        pass
    return {}


def get_app_setting(key: str, default: Any = None) -> Any:
    env_key = f"BC_{key.upper()}"
    if env_key in os.environ:
        return os.environ[env_key]
    app_sec = _read_app_secrets()
    return app_sec.get(key, default)


def _materialize_ca_pem(pem_text: str) -> str:
    global _CA_PEM_TEMP_FILE
    if _CA_PEM_TEMP_FILE and Path(_CA_PEM_TEMP_FILE).exists():
        return _CA_PEM_TEMP_FILE
    fd, path = tempfile.mkstemp(prefix="buildconnect_ca_", suffix=".pem")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(pem_text.strip() + "\n")
    _CA_PEM_TEMP_FILE = path
    return path


def get_db_config() -> Dict[str, Any]:
    """Load database configuration from Streamlit secrets or environment variables."""
    sec = _read_streamlit_secrets()

    host = os.environ.get("BC_DB_HOST", sec.get("host", "localhost"))
    port = int(os.environ.get("BC_DB_PORT", sec.get("port", 3306)))
    database = os.environ.get("BC_DB_NAME", sec.get("database", "buildconnect_db"))
    user = os.environ.get("BC_DB_USER", sec.get("user", "root"))
    password = os.environ.get("BC_DB_PASSWORD", sec.get("password", ""))
    pool_size = int(os.environ.get("BC_DB_POOL_SIZE", sec.get("pool_size", 5)))

    use_ssl_raw = os.environ.get("BC_DB_USE_SSL", sec.get("use_ssl", False))
    use_ssl = str(use_ssl_raw).lower() in ("1", "true", "yes")

    ssl_ca = os.environ.get("BC_DB_SSL_CA", sec.get("ssl_ca", ""))
    ssl_ca_pem = os.environ.get("BC_DB_SSL_CA_PEM", sec.get("ssl_ca_pem", ""))
    ssl_verify_raw = os.environ.get("BC_DB_SSL_VERIFY_CERT", sec.get("ssl_verify_cert", True))
    ssl_verify = str(ssl_verify_raw).lower() in ("1", "true", "yes")

    is_local = host in ("", "localhost", "127.0.0.1")
    cfg: Dict[str, Any] = {
        "host": host,
        "port": port,
        "database": database,
        "user": user,
        "password": password,
        "charset": "utf8mb4",
        "use_unicode": True,
        "autocommit": True,
        "connection_timeout": 2 if is_local else 10,
        "pool_size": max(1, min(pool_size, 20)),
    }

    if use_ssl:
        if ssl_ca_pem and not ssl_ca:
            ssl_ca = _materialize_ca_pem(ssl_ca_pem)
        if not ssl_ca:
            try:
                import certifi

                ssl_ca = certifi.where()
            except Exception:
                pass
        if ssl_ca:
            cfg["ssl_ca"] = ssl_ca
        cfg["ssl_disabled"] = False
        cfg["ssl_verify_cert"] = ssl_verify
    else:
        cfg["ssl_disabled"] = True

    return cfg


def _get_pool() -> pooling.MySQLConnectionPool:
    global _POOL, _POOL_SIGNATURE
    cfg = get_db_config()
    pool_size = cfg.pop("pool_size", 5)
    sig = (
        cfg["host"],
        cfg["port"],
        cfg["database"],
        cfg["user"],
        bool(cfg.get("ssl_disabled")),
        cfg.get("ssl_ca"),
    )
    if _POOL is None or _POOL_SIGNATURE != sig:
        _POOL = pooling.MySQLConnectionPool(
            pool_name="buildconnect_pool",
            pool_size=pool_size,
            pool_reset_session=False,
            **cfg,
        )
        _POOL_SIGNATURE = sig
    return _POOL


def reset_pool() -> None:
    global _POOL, _POOL_SIGNATURE, _ACTIVE_BACKEND_MODE
    _POOL = None
    _POOL_SIGNATURE = None
    _ACTIVE_BACKEND_MODE = "mysql"


def get_active_backend_mode() -> str:
    if _TEST_CONNECTION_FACTORY is not None:
        return "test"
    return _ACTIVE_BACKEND_MODE


def _should_use_local_sqlite() -> tuple[bool, bool]:
    """Return (force_sqlite, allow_auto_fallback)."""
    sec = _read_streamlit_secrets()
    engine = str(os.environ.get("BC_DB_ENGINE", sec.get("engine", "auto"))).strip().lower()
    env_name = str(get_app_setting("environment", "local")).strip().lower()
    host = str(os.environ.get("BC_DB_HOST", sec.get("host", "localhost"))).strip().lower()
    is_local_host = host in ("", "localhost", "127.0.0.1")

    if engine == "sqlite":
        return True, True
    if engine == "mysql":
        return False, False
    # Auto mode: allow embedded SQLite fallback only for local non-production runs
    return False, (env_name != "production" and is_local_host)


@contextmanager
def get_connection():
    """Borrow a database connection (MySQL pool, local embedded SQLite fallback, or test factory)."""
    global _ACTIVE_BACKEND_MODE

    if _TEST_CONNECTION_FACTORY is not None:
        conn = _TEST_CONNECTION_FACTORY()
        try:
            yield conn
        finally:
            if not getattr(conn, "_keep_open", False):
                conn.close()
        return

    force_sqlite, allow_fallback = _should_use_local_sqlite()
    if force_sqlite or _ACTIVE_BACKEND_MODE == "sqlite":
        from database.local_sqlite import get_local_sqlite_connection

        _ACTIVE_BACKEND_MODE = "sqlite"
        conn = get_local_sqlite_connection()
        try:
            yield conn
        finally:
            conn.close()
        return

    try:
        pool = _get_pool()
        conn = pool.get_connection()
    except Exception:
        if allow_fallback:
            from database.local_sqlite import get_local_sqlite_connection

            _ACTIVE_BACKEND_MODE = "sqlite"
            conn = get_local_sqlite_connection()
            try:
                yield conn
            finally:
                conn.close()
            return
        raise

    _ACTIVE_BACKEND_MODE = "mysql"
    try:
        last_used = getattr(conn, "_bc_last_used", 0.0)
        if last_used and (time.monotonic() - last_used) > 90.0:
            try:
                if not conn.is_connected():
                    conn.reconnect(attempts=2, delay=0)
                    setattr(conn, "_bc_tz_set", False)
            except Exception:
                pass
        if not getattr(conn, "_bc_tz_set", False):
            cur = conn.cursor()
            try:
                cur.execute("SET time_zone = '+05:30'")
            finally:
                cur.close()
            setattr(conn, "_bc_tz_set", True)
        yield conn
    finally:
        setattr(conn, "_bc_last_used", time.monotonic())
        conn.close()


@contextmanager
def db_transaction():
    """Context manager providing an atomic database transaction."""
    with get_connection() as conn:
        has_ac = hasattr(conn, "autocommit")
        if has_ac:
            conn.autocommit = False
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            if has_ac:
                try:
                    conn.autocommit = True
                except Exception:
                    pass


def fetch_one(sql: str, params: Optional[tuple | list | dict] = None) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(sql, params or ())
            return cur.fetchone()
        finally:
            cur.close()


def fetch_all(sql: str, params: Optional[tuple | list | dict] = None) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(sql, params or ())
            return cur.fetchall()
        finally:
            cur.close()


def execute(sql: str, params: Optional[tuple | list | dict] = None, commit: bool = True) -> Tuple[int, int]:
    """Execute an INSERT/UPDATE/DELETE statement and return (lastrowid, rowcount)."""
    with get_connection() as conn:
        cur = conn.cursor()
        try:
            cur.execute(sql, params or ())
            lastrowid = cur.lastrowid
            rowcount = cur.rowcount
            if commit and not getattr(conn, "autocommit", False):
                conn.commit()
            return lastrowid, rowcount
        except Exception:
            if commit and not getattr(conn, "autocommit", False):
                conn.rollback()
            raise
        finally:
            cur.close()


def health_check() -> Tuple[bool, str]:
    """Check whether the database is reachable and schema is initialized."""
    try:
        row = fetch_one("SELECT 1 AS ok")
        if not row or row.get("ok") != 1:
            return False, "Unexpected database health check response."
        tbl = fetch_one("SELECT COUNT(*) AS cnt FROM categories")
        return True, f"Connected ({tbl['cnt'] if tbl else 0} categories loaded)."
    except MySQLError as exc:
        return False, f"Database connection error: {exc.msg}"
    except Exception as exc:
        return False, f"Database error: {exc}"
