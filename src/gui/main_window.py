"""Main window for task selection and printing — native Cocoa."""

import threading

import AppKit
import Foundation
import objc
from PyObjCTools.AppHelper import callAfter

from ..task_card_generator.html_generator import create_task_image_from_html
from ..task_card_generator.printing import print_tasks
from ..task_card_generator.sources import source_from_settings


class TaskRowView(AppKit.NSView):
    """A single task row with checkbox and labels."""

    def initWithTask_printed_(self, task, printed):
        frame = Foundation.NSMakeRect(0, 0, 440, 52)
        self = objc.super(TaskRowView, self).initWithFrame_(frame)
        if self is None:
            return None

        self.task = task

        self.checkbox = AppKit.NSButton.alloc().initWithFrame_(
            Foundation.NSMakeRect(8, 14, 24, 24)
        )
        self.checkbox.setButtonType_(AppKit.NSButtonTypeSwitch)
        self.checkbox.setTitle_("")
        self.checkbox.setState_(AppKit.NSControlStateValueOff)
        self.addSubview_(self.checkbox)

        title = AppKit.NSTextField.labelWithString_(task.name)
        title.setFont_(AppKit.NSFont.systemFontOfSize_weight_(14, 0.5))
        title.setFrame_(Foundation.NSMakeRect(36, 27, 390, 20))
        self.addSubview_(title)

        parts = []
        if task.project:
            parts.append(task.project)
        if task.tags:
            parts.append(", ".join(task.tags))
        if task.due_date:
            parts.append(f"Due: {task.due_date}")
        if printed:
            parts.append("(printed)")

        subtitle_text = " | ".join(parts) if parts else ""
        subtitle = AppKit.NSTextField.labelWithString_(subtitle_text)
        subtitle.setFont_(AppKit.NSFont.systemFontOfSize_(11))
        subtitle.setTextColor_(AppKit.NSColor.secondaryLabelColor())
        subtitle.setFrame_(Foundation.NSMakeRect(36, 7, 390, 16))
        self.addSubview_(subtitle)

        return self

    @objc.python_method
    def isChecked(self):
        return self.checkbox.state() == AppKit.NSControlStateValueOn

    def setChecked_(self, val):
        state = AppKit.NSControlStateValueOn if val else AppKit.NSControlStateValueOff
        self.checkbox.setState_(state)


class MainWindowController(AppKit.NSObject):
    """Controller for the main task list window."""

    def initWithStore_engine_(self, store, engine):
        self = objc.super(MainWindowController, self).init()
        if self is None:
            return None

        self.store = store
        self.engine = engine
        self.tasks = []
        self.task_rows = []
        self.previewWindows = []

        self._buildWindow()
        self._refresh()
        return self

    @objc.python_method
    def _buildWindow(self):
        style = (
            AppKit.NSWindowStyleMaskTitled
            | AppKit.NSWindowStyleMaskClosable
            | AppKit.NSWindowStyleMaskResizable
            | AppKit.NSWindowStyleMaskMiniaturizable
        )
        self.window = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            Foundation.NSMakeRect(200, 200, 480, 600),
            style,
            AppKit.NSBackingStoreBuffered,
            False,
        )
        self.window.setTitle_("PrintDo")
        self.window.setMinSize_(Foundation.NSMakeSize(400, 400))
        self.window.center()

        content = self.window.contentView()

        title_label = AppKit.NSTextField.labelWithString_("Today's Tasks")
        title_label.setFont_(AppKit.NSFont.boldSystemFontOfSize_(20))
        title_label.setFrame_(Foundation.NSMakeRect(16, 556, 200, 28))
        content.addSubview_(title_label)

        self.refresh_button = AppKit.NSButton.alloc().initWithFrame_(
            Foundation.NSMakeRect(380, 558, 80, 28)
        )
        self.refresh_button.setTitle_("Refresh")
        self.refresh_button.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.refresh_button.setTarget_(self)
        self.refresh_button.setAction_(objc.selector(self.refreshClicked_, signature=b"v@:@"))
        content.addSubview_(self.refresh_button)

        self.scroll_view = AppKit.NSScrollView.alloc().initWithFrame_(
            Foundation.NSMakeRect(0, 60, 480, 490)
        )
        self.scroll_view.setHasVerticalScroller_(True)
        self.scroll_view.setAutoresizingMask_(
            AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable
        )
        self.scroll_view.setBorderType_(AppKit.NSNoBorder)

        self.list_view = AppKit.NSView.alloc().initWithFrame_(
            Foundation.NSMakeRect(0, 0, 480, 490)
        )
        self.scroll_view.setDocumentView_(self.list_view)
        content.addSubview_(self.scroll_view)

        # Status label
        self.statusLabel = AppKit.NSTextField.labelWithString_("")
        self.statusLabel.setFont_(AppKit.NSFont.systemFontOfSize_(11))
        self.statusLabel.setTextColor_(AppKit.NSColor.secondaryLabelColor())
        self.statusLabel.setFrame_(Foundation.NSMakeRect(16, 44, 440, 16))
        content.addSubview_(self.statusLabel)

        # Bottom bar
        bottom = AppKit.NSView.alloc().initWithFrame_(
            Foundation.NSMakeRect(0, 0, 480, 44)
        )

        select_all_btn = AppKit.NSButton.alloc().initWithFrame_(
            Foundation.NSMakeRect(16, 10, 90, 28)
        )
        select_all_btn.setTitle_("Select All")
        select_all_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        select_all_btn.setTarget_(self)
        select_all_btn.setAction_(objc.selector(self.selectAllClicked_, signature=b"v@:@"))
        bottom.addSubview_(select_all_btn)

        deselect_btn = AppKit.NSButton.alloc().initWithFrame_(
            Foundation.NSMakeRect(112, 10, 100, 28)
        )
        deselect_btn.setTitle_("Deselect All")
        deselect_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        deselect_btn.setTarget_(self)
        deselect_btn.setAction_(objc.selector(self.deselectAllClicked_, signature=b"v@:@"))
        bottom.addSubview_(deselect_btn)

        preview_btn = AppKit.NSButton.alloc().initWithFrame_(
            Foundation.NSMakeRect(256, 10, 74, 28)
        )
        preview_btn.setTitle_("Preview")
        preview_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        preview_btn.setTarget_(self)
        preview_btn.setAction_(objc.selector(self.previewClicked_, signature=b"v@:@"))
        bottom.addSubview_(preview_btn)

        self.print_button = AppKit.NSButton.alloc().initWithFrame_(
            Foundation.NSMakeRect(336, 10, 128, 28)
        )
        self.print_button.setTitle_("Print Selected")
        self.print_button.setAccessibilityTitle_("Print Selected")
        self.print_button.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.print_button.setKeyEquivalent_("\r")
        self.print_button.setTarget_(self)
        self.print_button.setAction_(objc.selector(self.printClicked_, signature=b"v@:@"))
        bottom.addSubview_(self.print_button)

        content.addSubview_(bottom)

    # --- ObjC action selectors (one argument: sender) ---

    def refreshClicked_(self, sender):
        self._refresh()

    def selectAllClicked_(self, sender):
        for row in self.task_rows:
            row.setChecked_(True)

    def deselectAllClicked_(self, sender):
        for row in self.task_rows:
            row.setChecked_(False)

    def printClicked_(self, sender):
        selected = self._getSelectedTasks()
        if not selected:
            self.statusLabel.setStringValue_("No tasks selected.")
            return
        self.statusLabel.setStringValue_(f"Printing {len(selected)} tasks...")
        self._set_busy(True)
        threading.Thread(
            target=self._print_selected, args=(selected,), daemon=True
        ).start()

    def previewClicked_(self, sender):
        selected = self._getSelectedTasks()
        if not selected:
            self.statusLabel.setStringValue_("Select a task to preview.")
            return
        self.statusLabel.setStringValue_("Rendering preview...")
        threading.Thread(
            target=self._doPreview, args=(selected[0],), daemon=True
        ).start()

    def setStatusText_(self, text):
        self.statusLabel.setStringValue_(text or "")

    def showPreviewImage_(self, image_path):
        image = AppKit.NSImage.alloc().initWithContentsOfFile_(image_path)
        if image is None:
            return

        size = image.size()
        style = (
            AppKit.NSWindowStyleMaskTitled | AppKit.NSWindowStyleMaskClosable
        )
        preview_win = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            Foundation.NSMakeRect(300, 200, size.width + 32, size.height + 32),
            style,
            AppKit.NSBackingStoreBuffered,
            False,
        )
        preview_win.setTitle_("Print Preview")
        preview_win.center()

        img_view = AppKit.NSImageView.alloc().initWithFrame_(
            Foundation.NSMakeRect(16, 16, size.width, size.height)
        )
        img_view.setImage_(image)
        img_view.setImageScaling_(AppKit.NSImageScaleProportionallyUpOrDown)
        preview_win.contentView().addSubview_(img_view)

        preview_win.makeKeyAndOrderFront_(None)
        self.previewWindows.append(preview_win)
        self.statusLabel.setStringValue_("Preview ready.")

    # --- Python-only methods (not ObjC selectors) ---

    @objc.python_method
    def _set_busy(self, busy):
        self.refresh_button.setEnabled_(not busy)
        self.print_button.setEnabled_(not busy)

    @objc.python_method
    def _refresh(self):
        self._set_busy(True)
        self.statusLabel.setStringValue_("Loading tasks…")
        self.tasks = []
        self._rebuild_rows(set())
        threading.Thread(target=self._load_tasks, daemon=True).start()

    @objc.python_method
    def _load_tasks(self):
        try:
            source = source_from_settings(self.store)
            tasks = source.today()
            printed_keys = self.store.get_printed_keys()
            status = f"{len(tasks)} tasks loaded from {source.label}" if tasks else "No tasks in Today."
        except Exception as error:
            tasks, printed_keys, status = [], set(), f"Error: {error}"
        callAfter(self._show_tasks, tasks, printed_keys, status)

    @objc.python_method
    def _show_tasks(self, tasks, printed_keys, status):
        self.tasks = tasks
        self._rebuild_rows(printed_keys)
        self.statusLabel.setStringValue_(status)
        self._set_busy(False)

    @objc.python_method
    def _rebuild_rows(self, printed_keys):
        for row in self.task_rows:
            row.removeFromSuperview()
        self.task_rows.clear()

        total_height = len(self.tasks) * 52
        self.list_view.setFrameSize_(
            Foundation.NSMakeSize(480, max(total_height, 490))
        )

        for i, task in enumerate(self.tasks):
            y = total_height - (i + 1) * 52
            row = TaskRowView.alloc().initWithTask_printed_(
                task, task.key in printed_keys
            )
            row.setFrame_(Foundation.NSMakeRect(0, y, 460, 52))
            self.list_view.addSubview_(row)
            self.task_rows.append(row)

    @objc.python_method
    def _getSelectedTasks(self):
        return [row.task for row in self.task_rows if row.isChecked()]

    @objc.python_method
    def _print_selected(self, tasks):
        try:
            summary = print_tasks(tasks, self.store, self.engine).summary
            printed_keys = self.store.get_printed_keys()
        except Exception as error:
            summary, printed_keys = f"Error: {error}", None
        callAfter(self._finish_print, summary, printed_keys)

    @objc.python_method
    def _finish_print(self, summary, printed_keys):
        if printed_keys is not None:
            self._rebuild_rows(printed_keys)
        self.statusLabel.setStringValue_(summary)
        self._set_busy(False)

    @objc.python_method
    def _doPreview(self, task):
        try:
            width = self.engine.get_render_width()
            scale = self.engine.get_print_scale()
            html = self.engine.render(task)
            image_path = create_task_image_from_html(html, width=width, scale=scale)
            if image_path:
                self.performSelectorOnMainThread_withObject_waitUntilDone_(
                    "showPreviewImage:", image_path, False
                )
        except Exception as e:
            self.performSelectorOnMainThread_withObject_waitUntilDone_(
                "setStatusText:", f"Preview error: {e}", False
            )

    @objc.python_method
    def show(self):
        self.window.makeKeyAndOrderFront_(None)
        AppKit.NSApp.activateIgnoringOtherApps_(True)


def open_main_window(store, engine):
    """Open the main window. Must be called on the main thread."""
    controller = MainWindowController.alloc().initWithStore_engine_(store, engine)
    controller.show()
    return controller
