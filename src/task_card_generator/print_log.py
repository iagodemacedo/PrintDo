"""Local SQLite database tracking printed tasks and app settings."""

import os
import sqlite3
from contextlib import closing
from datetime import datetime
from typing import Optional, Set


class PrintLog:
    """Track printed task keys and store app settings."""

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            app_support = os.path.expanduser(
                "~/Library/Application Support/PrintDo"
            )
            os.makedirs(app_support, exist_ok=True)
            db_path = os.path.join(app_support, "printdo.db")

        self.db_path = db_path
        self._create_tables()

    def _create_tables(self):
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            # Keep the schema rename and key rewrite in the same transaction.
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS printed_tasks (
                    task_key TEXT PRIMARY KEY,
                    task_name TEXT,
                    printed_at TEXT NOT NULL
                )
            """)
            columns = conn.execute("PRAGMA table_info(printed_tasks)")
            if any(column[1] == "things3_id" for column in columns):
                conn.execute(
                    "ALTER TABLE printed_tasks RENAME COLUMN things3_id TO task_key"
                )
                conn.execute("UPDATE printed_tasks SET task_key = 'things:' || task_key")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)

    def is_printed(self, key: str) -> bool:
        with closing(sqlite3.connect(self.db_path)) as conn:
            cur = conn.execute(
                "SELECT 1 FROM printed_tasks WHERE task_key = ?", (key,)
            )
            return cur.fetchone() is not None

    def mark_printed(self, key: str, name: str):
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.execute(
                "INSERT OR REPLACE INTO printed_tasks (task_key, task_name, printed_at) "
                "VALUES (?, ?, ?)",
                (key, name, datetime.now().isoformat()),
            )

    def get_printed_keys(self) -> Set[str]:
        with closing(sqlite3.connect(self.db_path)) as conn:
            return {row[0] for row in conn.execute("SELECT task_key FROM printed_tasks")}

    def clear_history(self):
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.execute("DELETE FROM printed_tasks")

    def get_setting(self, key: str, default: Optional[str] = None) -> Optional[str]:
        with closing(sqlite3.connect(self.db_path)) as conn:
            cur = conn.execute("SELECT value FROM settings WHERE key = ?", (key,))
            row = cur.fetchone()
            return row[0] if row else default

    def set_setting(self, key: str, value: str):
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )
