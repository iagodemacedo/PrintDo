#!/usr/bin/env python3
"""PrintDo - Print your Things 3 tasks on a thermal printer."""

import AppKit

from src.gui.menu_bar import PrintDoApp


def main():
    # Create NSApplication and hide Dock icon before rumps takes over
    AppKit.NSApplication.sharedApplication()
    AppKit.NSApp.setActivationPolicy_(
        AppKit.NSApplicationActivationPolicyAccessory
    )

    app = PrintDoApp()
    app.run()


if __name__ == "__main__":
    main()
