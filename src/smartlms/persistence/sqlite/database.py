"""SQLite connection handling and versioned schema migrations."""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from smartlms.domain.exceptions import PersistenceError

logger = logging.getLogger(__name__)

#: Current schema version. Bump when adding a migration below.
SCHEMA_VERSION = 2

_CREATE_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id              TEXT PRIMARY KEY,
        name                 TEXT NOT NULL,
        email                TEXT NOT NULL,
        password_hash        TEXT NOT NULL,
        role                 TEXT NOT NULL,
        must_change_password INTEGER NOT NULL DEFAULT 0,
        theme_preference     TEXT NOT NULL DEFAULT 'light',
        data                 TEXT NOT NULL DEFAULT '{}',
        created_at           TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS books (
        book_id          TEXT PRIMARY KEY,
        title            TEXT NOT NULL,
        author           TEXT NOT NULL DEFAULT '',
        isbn             TEXT UNIQUE,
        genre            TEXT,
        publication_year INTEGER DEFAULT 0,
        total_copies     INTEGER NOT NULL DEFAULT 1,
        available_copies INTEGER NOT NULL DEFAULT 1,
        description      TEXT DEFAULT '',
        borrow_count     INTEGER NOT NULL DEFAULT 0,
        rating           REAL NOT NULL DEFAULT 0.0,
        created_at       TEXT NOT NULL,
        pdf_path         TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS transactions (
        transaction_id   TEXT PRIMARY KEY,
        book_id          TEXT NOT NULL,
        user_id          TEXT NOT NULL,
        transaction_type TEXT NOT NULL,
        transaction_date TEXT NOT NULL,
        status           TEXT NOT NULL,
        payload          TEXT NOT NULL DEFAULT '{}',
        FOREIGN KEY (book_id) REFERENCES books(book_id),
        FOREIGN KEY (user_id) REFERENCES users(user_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS requests (
        request_id       TEXT PRIMARY KEY,
        book_id          TEXT NOT NULL,
        user_id          TEXT NOT NULL,
        request_date     TEXT NOT NULL,
        status           TEXT NOT NULL,
        approval_date    TEXT,
        approved_by      TEXT,
        rejection_reason TEXT,
        transaction_id   TEXT,
        FOREIGN KEY (book_id) REFERENCES books(book_id),
        FOREIGN KEY (user_id) REFERENCES users(user_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notifications (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id    TEXT NOT NULL,
        message    TEXT NOT NULL,
        category   TEXT NOT NULL DEFAULT 'Info',
        created_at TEXT NOT NULL,
        is_read    INTEGER NOT NULL DEFAULT 0
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_txn_user ON transactions(user_id, transaction_type)",
    "CREATE INDEX IF NOT EXISTS idx_txn_book ON transactions(book_id)",
    "CREATE INDEX IF NOT EXISTS idx_req_user ON requests(user_id, status)",
    "CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(user_id, is_read)",
)


class Database:
    """Owns the SQLite file: connections, PRAGMAs and schema migrations.

    One connection per thread (Flask serves requests on many), created lazily
    and closed together. ``sqlite3.Connection`` objects are not thread-safe,
    so sharing one across threads is a data-corruption bug waiting to happen.
    """

    def __init__(self, path: str | Path = "smartlms.db") -> None:
        self._path = str(path)
        self._local = threading.local()
        self._all_connections: list[sqlite3.Connection] = []
        self._lock = threading.Lock()
        if self._path != ":memory:":
            parent = Path(self._path).expanduser().resolve().parent
            parent.mkdir(parents=True, exist_ok=True)
        self.migrate()

    @property
    def path(self) -> str:
        """The path."""
        return self._path

    @property
    def connection(self) -> sqlite3.Connection:
        """The calling thread's connection, opened on first use."""
        conn: sqlite3.Connection | None = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self._path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            if self._path != ":memory:":
                conn.execute("PRAGMA journal_mode = WAL")
            self._local.conn = conn
            with self._lock:
                self._all_connections.append(conn)
        return conn

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
        """Run one parameterised statement.

        Every call site passes values as ``params`` — there is no string
        formatting of SQL anywhere in this package, which is what makes SQL
        injection structurally impossible rather than merely unlikely.
        """
        try:
            return self.connection.execute(sql, params)
        except sqlite3.Error as exc:
            raise PersistenceError(sql.strip().split("\n")[0][:80], exc) from exc

    def query(self, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        """Run a SELECT and return all rows."""
        return list(self.execute(sql, params).fetchall())

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
        """Run a SELECT and return the first row, or None."""
        row: sqlite3.Row | None = self.execute(sql, params).fetchone()
        return row

    def commit(self) -> None:
        """Commit the open transaction."""
        self.connection.commit()

    def rollback(self) -> None:
        """Discard the open transaction."""
        self.connection.rollback()

    def close(self) -> None:
        """Close every connection this database opened."""
        with self._lock:
            for conn in self._all_connections:
                try:
                    conn.close()
                except sqlite3.Error:  # pragma: no cover - best effort on shutdown
                    logger.debug("Ignoring error while closing connection", exc_info=True)
            self._all_connections.clear()
        self._local = threading.local()

    # --- migrations ---------------------------------------------------------------------
    def migrate(self) -> int:
        """Bring the schema up to :data:`SCHEMA_VERSION`; returns the version."""
        conn = self.connection
        conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
        row = conn.execute("SELECT version FROM schema_version").fetchone()
        current = int(row["version"]) if row else self._detect_legacy_version()
        if current < 0:
            # Brand-new file: create the current schema and skip the upgrades.
            for statement in _CREATE_STATEMENTS:
                conn.execute(statement)
            current = SCHEMA_VERSION
        if current < 1:
            for statement in _CREATE_STATEMENTS:
                conn.execute(statement)
            current = 1
        if current < 2:
            self._upgrade_legacy_to_v2(conn)
            current = 2
        conn.execute("DELETE FROM schema_version")
        conn.execute("INSERT INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,))
        conn.commit()
        return SCHEMA_VERSION

    def _detect_legacy_version(self) -> int:
        """0 when a pre-refactor database is present, -1 when the file is new."""
        tables = {
            r["name"]
            for r in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "users" not in tables:
            return -1
        columns = {r["name"] for r in self.connection.execute("PRAGMA table_info(users)")}
        return 0 if "password" in columns and "password_hash" not in columns else 1

    def _upgrade_legacy_to_v2(self, conn: sqlite3.Connection) -> None:
        """Convert a pre-refactor database in place.

        * ``users.password`` -> ``users.password_hash`` (values keep their old
          unsalted-SHA256 form; they are re-hashed on next successful login).
        * member JSON ``borrowed_books`` -> ``current_loans`` with real due
          dates recovered from the open issue transactions.
        * ``transactions.data`` -> ``transactions.payload``.
        """
        for statement in _CREATE_STATEMENTS:
            conn.execute(statement)
        user_columns = _columns(conn, "users")
        if "password" in user_columns and "password_hash" not in user_columns:
            _add_column(conn, "users", "password_hash", "TEXT NOT NULL DEFAULT ''")
            conn.execute("UPDATE users SET password_hash = password")
        _add_column(conn, "users", "must_change_password", "INTEGER NOT NULL DEFAULT 1")
        _add_column(conn, "users", "theme_preference", "TEXT NOT NULL DEFAULT 'light'")
        _add_column(conn, "users", "data", "TEXT NOT NULL DEFAULT '{}'")
        _add_column(conn, "books", "pdf_path", "TEXT")
        _add_column(conn, "transactions", "payload", "TEXT NOT NULL DEFAULT '{}'")
        if "data" in _columns(conn, "transactions"):
            conn.execute("UPDATE transactions SET payload = data WHERE payload = '{}'")

        due_dates: dict[tuple[str, str], str] = {}
        for row in conn.execute(
            "SELECT user_id, book_id, payload FROM transactions WHERE transaction_type = 'Issue'"
        ):
            payload = _loads(row["payload"])
            if payload.get("due_date") and not payload.get("return_date"):
                due_dates[(row["user_id"], row["book_id"])] = str(payload["due_date"])

        for row in conn.execute("SELECT user_id, data FROM users WHERE role = 'Member'"):
            data = _loads(row["data"])
            if "current_loans" in data:
                continue
            loans = {
                book_id: due_dates.get((row["user_id"], book_id), "")
                for book_id in data.pop("borrowed_books", [])
            }
            data["current_loans"] = {k: v for k, v in loans.items() if v}
            data["history"] = data.pop("borrow_history", [])
            data["favourite_genres"] = data.pop("favorite_genres", [])
            data.pop("password", None)  # never keep credentials in the JSON blob
            conn.execute(
                "UPDATE users SET data = ? WHERE user_id = ?",
                (json.dumps(data), row["user_id"]),
            )
        logger.info("Migrated legacy database at %s to schema v%s", self._path, SCHEMA_VERSION)


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    """Column names of ``table`` (identifier comes from this module, never input)."""
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def _add_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    """Add a column when a legacy database is missing it.

    Table/column names are literals from this module — never user input — so
    the f-string cannot carry an injection. Values are always parameterised.
    """
    if column not in _columns(conn, table):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _loads(raw: Any) -> dict[str, Any]:
    """Parse a JSON column that may be NULL or malformed."""
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        logger.warning("Ignoring malformed JSON column")
        return {}
    return parsed if isinstance(parsed, dict) else {}


def rows_to_dicts(rows: Iterator[sqlite3.Row]) -> list[dict[str, Any]]:
    """Convert sqlite3 rows to plain dicts."""
    return [dict(row) for row in rows]
