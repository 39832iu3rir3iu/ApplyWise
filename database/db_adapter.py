
import os
import re
import sqlite3
import logging

from config import DATABASE_PATH, DATABASE_DIR

logger = logging.getLogger(__name__)


class HybridRow(dict):
    """Supports both row['column'] and row[0]."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


class CompatibleCursor:
    def __init__(self, cursor, is_postgres=False):
        self.cursor = cursor
        self.is_postgres = is_postgres
        self.lastrowid = None

    @property
    def rowcount(self):
        return self.cursor.rowcount

    def execute(self, query, params=()):
        query = str(query).strip()
        self.lastrowid = None

        if self.is_postgres:
            # SQLite PRAGMA replacements
            pragma = re.match(
                r"PRAGMA\s+table_info\s*\(\s*['\"]?(\w+)['\"]?\s*\)",
                query,
                re.IGNORECASE
            )

            if pragma:
                table = pragma.group(1)
                self.cursor.execute("""
                    SELECT
                        column_name AS name
                    FROM information_schema.columns
                    WHERE table_schema = current_schema()
                    AND table_name = %s
                    ORDER BY ordinal_position
                """, (table,))
                return self

            if re.match(
                r"PRAGMA\s+(journal_mode|synchronous|foreign_keys|busy_timeout)",
                query,
                re.IGNORECASE
            ):
                return self

            # SQLite auto-increment to PostgreSQL serial
            query = re.sub(
                r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT",
                "SERIAL PRIMARY KEY",
                query,
                flags=re.IGNORECASE
            )

            # INSERT OR IGNORE compatibility
            ignore_insert = bool(re.search(
                r"INSERT\s+OR\s+IGNORE\s+INTO",
                query,
                re.IGNORECASE
            ))

            query = re.sub(
                r"INSERT\s+OR\s+IGNORE\s+INTO",
                "INSERT INTO",
                query,
                flags=re.IGNORECASE
            )

            if ignore_insert and not re.search(
                r"ON\s+CONFLICT",
                query,
                re.IGNORECASE
            ):
                query = query.rstrip().rstrip(";")
                query += " ON CONFLICT DO NOTHING"

            # Automatically retrieve generated ID
            is_insert = bool(re.match(
                r"INSERT\s+INTO",
                query,
                re.IGNORECASE
            ))

            if is_insert and not re.search(
                r"\bRETURNING\b",
                query,
                re.IGNORECASE
            ):
                query = query.rstrip().rstrip(";")
                query += " RETURNING id"

            query = query.replace("?", "%s")

        self.cursor.execute(query, params)

        if self.is_postgres and is_insert:
            returned = self.cursor.fetchone()
            if returned:
                self.lastrowid = (
                    returned["id"]
                    if isinstance(returned, dict)
                    else returned[0]
                )

        return self

    def fetchone(self):
        row = self.cursor.fetchone()
        if row is None:
            return None
        return HybridRow(row) if isinstance(row, dict) else row

    def fetchall(self):
        rows = self.cursor.fetchall()
        return [
            HybridRow(row) if isinstance(row, dict) else row
            for row in rows
        ]

    def close(self):
        self.cursor.close()


class CompatibleConnection:
    def __init__(self, raw_connection, is_postgres=False):
        self.raw = raw_connection
        self.is_postgres = is_postgres

    def execute(self, query, params=()):
        cursor = self.raw.cursor()
        return CompatibleCursor(
            cursor,
            self.is_postgres
        ).execute(query, params)

    def cursor(self):
        return CompatibleCursor(
            self.raw.cursor(),
            self.is_postgres
        )

    def commit(self):
        self.raw.commit()

    def rollback(self):
        self.raw.rollback()

    def close(self):
        self.raw.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            if exc_type is None:
                self.commit()
            else:
                self.rollback()
        finally:
            self.close()

        return False


def get_database_url():
    return os.getenv("DATABASE_URL", "").strip()


def is_postgres():
    return bool(get_database_url())


def get_raw_connection():

    database_url = get_database_url()

    if database_url:
        try:
            import psycopg
            from psycopg.rows import dict_row

            # Render may provide the older postgres:// prefix.
            database_url = re.sub(
                r"^postgres://",
                "postgresql://",
                database_url,
                flags=re.IGNORECASE
            )

            raw = psycopg.connect(
                database_url,
                row_factory=dict_row,
                connect_timeout=15
            )

            logger.info("PostgreSQL connection established.")

            return CompatibleConnection(
                raw,
                is_postgres=True
            )

        except Exception:
            logger.exception("PostgreSQL connection failed.")
            raise

    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    raw = sqlite3.connect(
        str(DATABASE_PATH),
        timeout=30
    )

    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    raw.execute("PRAGMA busy_timeout = 30000")

    logger.info("SQLite connection established.")

    return CompatibleConnection(
        raw,
        is_postgres=False
    )


def get_database_type():
    return "postgresql" if is_postgres() else "sqlite"


def close_connection(conn):
    if conn is not None:
        conn.close()
