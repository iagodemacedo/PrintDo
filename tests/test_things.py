import unittest
from subprocess import CompletedProcess, TimeoutExpired
from unittest.mock import patch

from Foundation import NSLocale

from src.task_card_generator.tasks import Task, TaskSourceError
from src.task_card_generator.things import ThingsSource


class ThingsSourceTests(unittest.TestCase):
    def test_reads_iso_due_dates_and_multiline_notes(self):
        raw = "|||TASK|||".join(
            (
                "|||".join(
                    ("thing-1", "Buy coffee", "Dark roast\nBeans", "2026-12-11", "Home", "shop, urgent")
                ),
                "|||".join(("thing-2", "Call the plumber", "", "", "", "")),
                "\n",
            )
        )
        with (
            patch("src.task_card_generator.things.subprocess.run") as osascript,
            patch("src.task_card_generator.tasks.NSLocale") as locale,
        ):
            locale.currentLocale.return_value = NSLocale.localeWithLocaleIdentifier_("pt_BR")
            osascript.return_value = CompletedProcess(["osascript"], 0, stdout=raw)
            tasks = ThingsSource().today()

        self.assertEqual(
            tasks,
            [
                Task(
                    source="things",
                    id="thing-1",
                    name="Buy coffee",
                    notes="Dark roast\nBeans",
                    due_date="sexta-feira, 11 de dezembro de 2026",
                    tags=("shop", "urgent"),
                    project="Home",
                ),
                Task(source="things", id="thing-2", name="Call the plumber"),
            ],
        )

    def test_surfaces_applescript_stderr(self):
        with patch("src.task_card_generator.things.subprocess.run") as osascript:
            osascript.return_value = CompletedProcess(["osascript"], 1, stderr="Event timed out. (-1712)\n")
            with self.assertRaisesRegex(TaskSourceError, r"Event timed out\. \(-1712\)"):
                ThingsSource().today()

            osascript.side_effect = TimeoutExpired(["osascript"], 15, stderr=b"Waiting for Things")
            with self.assertRaisesRegex(TaskSourceError, "Waiting for Things"):
                ThingsSource().today()
