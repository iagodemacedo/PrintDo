"""Serialize task batches sent to the thermal printer."""

import threading
import time
from dataclasses import dataclass
from typing import Iterable, Tuple

from .html_generator import create_task_image_from_html
from .print_log import PrintLog
from .printer import print_to_thermal_printer
from .tasks import Task
from .template_engine import TemplateEngine

_PRINT_LOCK = threading.Lock()
_next_job_at = 0.0


@dataclass(frozen=True)
class PrintReport:
    printed: int
    attempted: int
    errors: Tuple[str, ...]

    @property
    def summary(self) -> str:
        if self.errors:
            return f"Printed {self.printed}/{self.attempted}. Errors: {' | '.join(self.errors)}"
        return f"Printed {self.printed} tasks."


def print_tasks(
    tasks: Iterable[Task],
    store: PrintLog,
    engine: TemplateEngine,
    *,
    skip_printed: bool = False,
) -> PrintReport:
    global _next_job_at

    # WebKit dispatches rendering back to the main thread and waits there.
    if threading.current_thread() is threading.main_thread():
        raise RuntimeError("Print tasks from a worker thread.")

    with _PRINT_LOCK:
        printer_name = store.get_setting("printer_name")
        width = engine.get_render_width()
        scale = engine.get_print_scale()
        top_margin, bottom_margin = engine.get_margins()
        printed = attempted = 0
        errors = []
        for task in tasks:
            if skip_printed and store.is_printed(task.key):
                continue
            attempted += 1
            try:
                html = engine.render(task)
                image_path = create_task_image_from_html(html, width=width, scale=scale)
                delay = _next_job_at - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                try:
                    print_to_thermal_printer(
                        image_path, printer_name,
                        top_margin=top_margin, bottom_margin=bottom_margin,
                    )
                finally:
                    _next_job_at = time.monotonic() + 2
                store.mark_printed(task.key, task.name)
                printed += 1
            except Exception as error:
                errors.append(f"{task.name}: {error}")

    return PrintReport(printed, attempted, tuple(errors))
