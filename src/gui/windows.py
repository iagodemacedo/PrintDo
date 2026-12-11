"""Create the app's windows."""

import AppKit


def new_window(frame, style, title):
    window = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        frame, style, AppKit.NSBackingStoreBuffered, False
    )
    # AppKit frees a closed window by default while Python still holds it, and a
    # later use of that dangling object crashes the app.
    window.setReleasedWhenClosed_(False)
    window.setTitle_(title)
    return window
