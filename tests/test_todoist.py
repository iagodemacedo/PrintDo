import json
import os
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from Foundation import NSLocale

from src.task_card_generator.tasks import Task, TaskSourceError
from src.task_card_generator.todoist import TodoistSource


class FakeTodoistHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        params = parse_qs(url.query)
        self.server.requests.append((url.path, params, self.headers.get("Authorization")))
        key = (url.path, params.get("cursor", [None])[0])
        status, body = self.server.responses.get(key, (404, {}))
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

    def log_message(self, *args):
        pass


class TodoistSourceTests(unittest.TestCase):
    TASKS = "/api/v1/tasks/filter"
    PROJECTS = "/api/v1/projects"

    def setUp(self):
        self.server = self.enterContext(HTTPServer(("127.0.0.1", 0), FakeTodoistHandler))
        self.server.requests = []
        self.server.responses = {}
        self.enterContext(
            patch.dict(os.environ, {
                "PRINTDO_TODOIST_API": f"http://127.0.0.1:{self.server.server_port}/api/v1",
                "no_proxy": "127.0.0.1",
            })
        )
        worker = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(self.server.shutdown)

    def test_fetches_all_pages_and_maps_tasks_in_order(self):
        next_tasks = "tasks +/="
        next_projects = "projects +/="
        self.server.responses.update({
            (self.TASKS, None): (200, {
                "results": [
                    {
                        "id": 12,
                        "content": "**Read** [the report](https://example.org/reports_(old))",
                        "description": "__Next__ [step](https://example.org/next)\nSend an email.",
                        "due": {"date": "2026-12-11T23:45:00-03:00"},
                        "labels": ["work", "urgent"],
                        "project_id": "work",
                    },
                ],
                "next_cursor": next_tasks,
            }),
            (self.TASKS, next_tasks): (200, {
                "results": [
                    {
                        "id": "a2",
                        "content": "Buy coffee",
                        "description": "",
                        "due": None,
                        "labels": [],
                        "project_id": 3,
                    },
                ],
                "next_cursor": None,
            }),
            (self.PROJECTS, None): (200, {
                "results": [{"id": "3", "name": "Inbox", "inbox_project": True}],
                "next_cursor": next_projects,
            }),
            (self.PROJECTS, next_projects): (200, {
                "results": [{"id": "work", "name": "Work", "inbox_project": False}],
                "next_cursor": None,
            }),
        })
        with patch("src.task_card_generator.tasks.NSLocale") as locale:
            locale.currentLocale.return_value = NSLocale.localeWithLocaleIdentifier_("pt_BR")
            tasks = TodoistSource("local-test-token").today()

        self.assertEqual(tasks, [
            Task(
                source="todoist",
                id="12",
                name="Read the report",
                notes="Next step\nSend an email.",
                due_date="sexta-feira, 11 de dezembro de 2026",
                tags=("work", "urgent"),
                project="Work",
            ),
            Task(source="todoist", id="a2", name="Buy coffee"),
        ])
        token = "Bearer local-test-token"
        query = {"query": ["today | overdue"], "limit": ["200"]}
        self.assertCountEqual(self.server.requests, [
            (self.TASKS, query, token),
            (self.TASKS, {**query, "cursor": [next_tasks]}, token),
            (self.PROJECTS, {"limit": ["200"]}, token),
            (self.PROJECTS, {"limit": ["200"], "cursor": [next_projects]}, token),
        ])

    def test_reports_http_errors(self):
        for status, message in (
            (401, "Todoist rejected the API token. Check it in Settings."),
            (403, "Todoist rejected the API token. Check it in Settings."),
            (429, "Todoist error 429."),
        ):
            with self.subTest(status=status):
                self.server.responses[(self.TASKS, None)] = (status, {})
                with self.assertRaises(TaskSourceError) as caught:
                    TodoistSource("local-test-token").today()
                self.assertEqual(str(caught.exception), message)

    def test_rejects_bad_json_and_response_shape(self):
        for body in (b"invalid JSON", {"results": {}, "next_cursor": None}):
            with self.subTest(body=body):
                self.server.responses[(self.TASKS, None)] = (200, body)
                with self.assertRaises(TaskSourceError) as caught:
                    TodoistSource("local-test-token").today()
                self.assertEqual(str(caught.exception), "Unexpected response from Todoist.")

    def test_empty_token_makes_no_request(self):
        for token in (None, ""):
            with self.subTest(token=token):
                with self.assertRaises(TaskSourceError) as caught:
                    TodoistSource(token).today()
                self.assertEqual(str(caught.exception), "Add your Todoist API token in Settings.")
        self.assertEqual(self.server.requests, [])
