"""Menu bar application using rumps."""

import sys
import threading

import rumps

from ..task_card_generator.config import DEFAULT_POLL_INTERVAL
from ..task_card_generator.print_log import PrintLog
from ..task_card_generator.printing import print_tasks
from ..task_card_generator.sources import source_from_settings
from ..task_card_generator.tasks import TaskSourceError
from ..task_card_generator.template_engine import TemplateEngine


def notify(message):
    try:
        rumps.notification("PrintDo", "", message)
    except RuntimeError:
        print(f"PrintDo: {message}", file=sys.stderr)


class PrintDoApp(rumps.App):
    def __init__(self):
        super().__init__("PrintDo", quit_button="Quit")

        self.print_log = PrintLog()
        self.template_engine = TemplateEngine()
        self._poll_timer = None
        self._poll_in_flight = threading.Event()
        self._window_refs = []

        self.auto_print_item = rumps.MenuItem(
            "Auto-Print: OFF", callback=self.toggle_auto_print
        )

        self.menu = [
            rumps.MenuItem("Open PrintDo", callback=self.open_main_window),
            None,
            rumps.MenuItem("Print All Today", callback=self.print_all_today),
            self.auto_print_item,
            None,
            rumps.MenuItem("Edit Template...", callback=self.open_template_editor),
            rumps.MenuItem("Settings...", callback=self.open_settings),
        ]

    def open_main_window(self, _):
        from .main_window import open_main_window

        controller = open_main_window(self.print_log, self.template_engine)
        self._window_refs.append(controller)

    def print_all_today(self, _):
        threading.Thread(target=self._do_print_all, daemon=True).start()

    def _do_print_all(self):
        try:
            tasks = source_from_settings(self.print_log).today()
            message = (
                print_tasks(tasks, self.print_log, self.template_engine).summary
                if tasks else "No tasks in Today."
            )
        except TaskSourceError as error:
            message = str(error)
        except Exception as error:
            message = f"Error: {error}"
        notify(message)

    def toggle_auto_print(self, sender):
        if self._poll_timer is None:
            self._start_polling()
            sender.title = "Auto-Print: ON"
        else:
            self._poll_timer.stop()
            self._poll_timer = None
            sender.title = "Auto-Print: OFF"

    def _start_polling(self):
        interval = int(self.print_log.get_setting("poll_interval", str(DEFAULT_POLL_INTERVAL)))
        self._poll_timer = rumps.Timer(self._poll_tick, interval)
        self._poll_timer.start()

    def restart_polling(self):
        if self._poll_timer is not None:
            self._poll_timer.stop()
            self._start_polling()

    def _poll_tick(self, _):
        if self._poll_in_flight.is_set():
            return
        self._poll_in_flight.set()
        threading.Thread(target=self._poll_once, daemon=True).start()

    def _poll_once(self):
        try:
            tasks = source_from_settings(self.print_log).today()
            report = print_tasks(tasks, self.print_log, self.template_engine, skip_printed=True)
            if report.printed:
                notify(f"Auto-printed {report.printed} new tasks.")
            if report.errors:
                print(f"PrintDo Auto-Print: {report.summary}", file=sys.stderr)
        except Exception as error:
            print(f"PrintDo Auto-Print: {error}", file=sys.stderr)
        finally:
            self._poll_in_flight.clear()

    def open_template_editor(self, _):
        from .template_editor import open_template_editor

        controller = open_template_editor()
        self._window_refs.append(controller)

    def open_settings(self, _):
        from .settings_window import open_settings_window

        controller = open_settings_window(self)
        self._window_refs.append(controller)
