"""Task sources the user can pick in Settings."""

from .keychain import read_todoist_token
from .things import ThingsSource
from .todoist import TodoistSource

DEFAULT_SOURCE = "things"
SOURCES = {"things": ThingsSource, "todoist": TodoistSource}


def source_from_settings(store):
    source = SOURCES.get(store.get_setting("task_source"), SOURCES[DEFAULT_SOURCE])
    if source is TodoistSource:
        return source(read_todoist_token())
    return source()
