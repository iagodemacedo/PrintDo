"""Task data shared by the sources, templates, and print history."""

from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from typing import Dict, Optional, Tuple

from Foundation import (
    NSDate,
    NSDateFormatter,
    NSDateFormatterFullStyle,
    NSDateFormatterNoStyle,
    NSLocale,
    NSTimeZone,
)
from objc import autorelease_pool

from .keychain import read_todoist_token
from .things import ThingsSource
from .todoist import TodoistSource


@dataclass(frozen=True)
class Task:
    source: str
    id: str
    name: str
    notes: str = ""
    due_date: Optional[str] = None
    tags: Tuple[str, ...] = ()
    project: Optional[str] = None

    @property
    def key(self) -> str:
        return f"{self.source}:{self.id}"


class TaskSourceError(Exception):
    """A task source error safe to show in the UI."""


def format_due_date(d: date) -> str:
    timestamp = datetime.combine(d, time.min, tzinfo=timezone.utc).timestamp()
    with autorelease_pool():
        formatter = NSDateFormatter.alloc().init()
        formatter.setLocale_(NSLocale.currentLocale())
        formatter.setTimeZone_(NSTimeZone.timeZoneForSecondsFromGMT_(0))
        formatter.setDateStyle_(NSDateFormatterFullStyle)
        formatter.setTimeStyle_(NSDateFormatterNoStyle)
        return formatter.stringFromDate_(NSDate.dateWithTimeIntervalSince1970_(timestamp))


DEFAULT_SOURCE = "things"
SOURCES: Dict[str, type] = {"things": ThingsSource, "todoist": TodoistSource}


def source_from_settings(store):
    source = SOURCES.get(store.get_setting("task_source"), SOURCES[DEFAULT_SOURCE])
    if source is TodoistSource:
        return source(read_todoist_token())
    return source()
