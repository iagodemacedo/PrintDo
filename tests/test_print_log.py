import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from src.task_card_generator.print_log import PrintLog


class PrintLogTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.db_path = str(Path(directory) / "printdo.db")

    def test_migrates_legacy_history_on_open(self):
        printed_at = "2025-02-15T09:30:00"
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.executescript("""
                CREATE TABLE printed_tasks (
                    things3_id TEXT PRIMARY KEY,
                    task_name TEXT,
                    printed_at TEXT NOT NULL
                );
                CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT);
                INSERT INTO settings VALUES ('printer_name', 'Existing_Printer');
            """)
            conn.execute(
                "INSERT INTO printed_tasks VALUES (?, ?, ?)",
                ("task-1", "Buy coffee", printed_at),
            )

        store = PrintLog(self.db_path)
        self.assertEqual(store.get_printed_keys(), {"things:task-1"})
        self.assertTrue(store.is_printed("things:task-1"))
        self.assertFalse(store.is_printed("todoist:task-1"))
        self.assertEqual(store.get_setting("printer_name"), "Existing_Printer")

        reopened = PrintLog(self.db_path)
        self.assertEqual(reopened.get_printed_keys(), {"things:task-1"})
        with closing(sqlite3.connect(self.db_path)) as conn:
            self.assertEqual(
                conn.execute("SELECT task_name, printed_at FROM printed_tasks").fetchall(),
                [("Buy coffee", printed_at)],
            )

    def test_mark_printed_from_a_worker(self):
        store = PrintLog(self.db_path)
        with ThreadPoolExecutor(max_workers=1) as worker:
            worker.submit(store.mark_printed, "todoist:task-1", "Buy coffee").result()

        self.assertEqual(store.get_printed_keys(), {"todoist:task-1"})
        self.assertTrue(PrintLog(self.db_path).is_printed("todoist:task-1"))
