#!/usr/bin/env python3
"""Entry point for PrintDo."""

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
