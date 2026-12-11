"""Read Todoist tasks and projects through the Todoist API."""

import json
import os
import re
from datetime import date
from typing import TYPE_CHECKING, List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

if TYPE_CHECKING:
    from .tasks import Task


_MARKDOWN_LINK = re.compile(r"(?<!!)\[([^\]\n]*)\]\((?:[^()\n]|\([^()\n]*\))*\)")


def plain(text: str) -> str:
    return _MARKDOWN_LINK.sub(r"\1", text).replace("**", "").replace("__", "")


def _as_id(value) -> str:
    if type(value) not in (str, int):
        raise ValueError
    return str(value)


class TodoistSource:
    label = "Todoist"

    def __init__(self, token: Optional[str]):
        self._token = token.strip() if token else None

    def today(self) -> List["Task"]:
        from .tasks import Task, TaskSourceError, format_due_date

        if not self._token:
            raise TaskSourceError("Add your Todoist API token in Settings.")

        base = os.environ.get("PRINTDO_TODOIST_API", "https://api.todoist.com/api/v1").rstrip("/")
        try:
            items = list(self._items(f"{base}/tasks/filter", query="today | overdue"))
            projects = {}
            for project in self._items(f"{base}/projects"):
                project_name = project["name"]
                is_inbox = project.get("inbox_project", False)
                if not isinstance(project_name, str) or not isinstance(is_inbox, bool):
                    raise ValueError
                projects[_as_id(project["id"])] = (project_name, is_inbox)

            tasks = []
            for item in items:
                project_name, is_inbox = projects.get(_as_id(item["project_id"]), (None, False))
                due = item["due"]
                labels = item["labels"]
                if not isinstance(labels, list) or any(
                    not isinstance(label, str) for label in labels
                ):
                    raise ValueError
                tasks.append(
                    Task(
                        source="todoist",
                        id=_as_id(item["id"]),
                        name=plain(item["content"]),
                        notes=plain(item["description"]),
                        due_date=(
                            format_due_date(date.fromisoformat(due["date"][:10]))
                            if due is not None else None
                        ),
                        tags=tuple(labels),
                        project=None if is_inbox else project_name,
                    )
                )
            return tasks
        except HTTPError as error:
            error.close()
            if error.code in (401, 403):
                raise TaskSourceError("Todoist rejected the API token. Check it in Settings.") from None
            raise TaskSourceError(f"Todoist error {error.code}.") from None
        except (URLError, OSError):
            raise TaskSourceError("Could not reach Todoist. Check your connection.") from None
        except (KeyError, TypeError, ValueError):
            raise TaskSourceError("Unexpected response from Todoist.") from None

    def _items(self, url, **filters):
        params = {**filters, "limit": 200}
        cursors = set()
        while True:
            request = Request(
                f"{url}?{urlencode(params)}",
                headers={"Authorization": f"Bearer {self._token}"},
            )
            with urlopen(request, timeout=15) as response:
                page = json.load(response)
            items = page["results"]
            cursor = page["next_cursor"]
            if not isinstance(items, list):
                raise ValueError
            yield from items
            if cursor is None:
                return
            if not isinstance(cursor, str) or cursor in cursors:
                raise ValueError
            cursors.add(cursor)
            params["cursor"] = cursor
