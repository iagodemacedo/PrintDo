"""Read the Things 3 Today list with AppleScript."""

import subprocess
from datetime import date
from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from .tasks import Task


FIELD_SEP = "|||"
TASK_SEP = "|||TASK|||"
TODAY_SCRIPT = '''
tell application "Things3"
    set taskList to to dos of list "Today"
    set output to ""
    repeat with t in taskList
        set tid to id of t
        set tname to name of t
        set tnotes to notes of t
        if tnotes is missing value then set tnotes to ""
        set tdue to ""
        try
            set dueValue to due date of t
            if dueValue is not missing value then
                set dueYear to text -4 thru -1 of ("0000" & (year of dueValue as integer))
                set dueMonth to text -2 thru -1 of ("0" & (month of dueValue as integer))
                set dueDay to text -2 thru -1 of ("0" & (day of dueValue as integer))
                set tdue to dueYear & "-" & dueMonth & "-" & dueDay
            end if
        end try
        set tproject to ""
        try
            set tproject to name of project of t
        end try
        set ttags to tag names of t
        if ttags is missing value then set ttags to ""
        set output to output & tid & "|||" & tname & "|||" & tnotes & "|||" & tdue & "|||" & tproject & "|||" & ttags & "|||TASK|||"
    end repeat
    return output
end tell
'''


class ThingsSource:
    label = "Things 3"

    def today(self) -> List["Task"]:
        from .tasks import TaskSourceError

        try:
            result = subprocess.run(
                ["osascript", "-e", TODAY_SCRIPT],
                capture_output=True,
                text=True,
                timeout=15,
            )
        except subprocess.TimeoutExpired as error:
            stderr = error.stderr
            if isinstance(stderr, bytes):
                stderr = stderr.decode(errors="replace")
            detail = (stderr or "").strip() or "Things 3 did not respond in 15 seconds."
            raise TaskSourceError(f"AppleScript timed out: {detail}") from None
        except OSError as error:
            raise TaskSourceError(f"Could not query Things 3: {error}") from None

        if result.returncode != 0:
            raise TaskSourceError(f"AppleScript error: {result.stderr.strip()}")
        try:
            return _parse_tasks(result.stdout)
        except ValueError:
            raise TaskSourceError("Unexpected response from Things 3.") from None


def _parse_tasks(raw: str) -> List["Task"]:
    from .tasks import Task, format_due_date

    tasks = []
    for block in raw.split(TASK_SEP):
        if not block.strip():
            continue
        task_id, name, notes, due, project, tags = (
            field.strip() for field in block.split(FIELD_SEP)
        )
        tasks.append(
            Task(
                source="things",
                id=task_id,
                name=name,
                notes=notes,
                due_date=format_due_date(date.fromisoformat(due)) if due else None,
                tags=tuple(tags.split(", ")) if tags else (),
                project=project or None,
            )
        )
    return tasks
