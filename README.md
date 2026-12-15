# PrintDo

A macOS menu bar app that prints tasks from Things 3 or Todoist on a thermal receipt printer.

![macOS](https://img.shields.io/badge/macOS-13%2B-blue)
![Python](https://img.shields.io/badge/Python-3.12-green)
![License](https://img.shields.io/badge/License-MIT-yellow)

## How it works

PrintDo reads the Things 3 Today list through AppleScript or fetches today's and overdue tasks from Todoist. It renders task cards in WebKit and sends them to your thermal printer through CUPS.

## Features

- **Menu bar app** — lives in the macOS menu bar, no Dock icon
- **Task list window** — select and print individual tasks or all at once
- **Auto-print** — polls the selected task source and prints tasks that were not printed yet
- **Drag-and-drop template editor** — reorder blocks (title, project, due date, tags, notes, separators), toggle visibility, adjust font sizes, margins, render width, and print quality
- **High-resolution output** — renders at configurable scale (1x–3x) with DPI metadata for sharp prints at 203 DPI
- **Print log** — tracks printed tasks (SQLite) to avoid duplicates during auto-print

## Requirements

- macOS 13+
- Python 3.12
- Things 3 or a Todoist account with an API token.
- 80mm thermal printer (tested with Epson TM-T20X II) configured in CUPS

## Installation

```bash
git clone https://github.com/iagodemacedo/PrintDo.git
cd PrintDo

python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

### Run from source

```bash
source venv/bin/activate
python main.py
```

### Build standalone .app

```bash
source venv/bin/activate
pip install pyinstaller
pyinstaller PrintDo.spec

# The app is at dist/PrintDo.app
cp -R dist/PrintDo.app /Applications/
```

### Choose a task source

1. Open **Settings...** from the PrintDo menu.
2. Under **Tasks from**, choose **Things 3** or **Todoist**.
3. For Todoist, copy your API token from **Developer** in [Todoist's integration settings](https://app.todoist.com/app/settings/integrations).
4. Paste the token into **Todoist API token** if you chose Todoist.
5. Click **Save**.

PrintDo stores your Todoist API token in the macOS Keychain.

### Menu bar options

| Menu item | Description |
|---|---|
| **Open PrintDo** | Task list — select tasks, preview, and print |
| **Print All Today** | Print all tasks from the selected source |
| **Auto-Print** | Toggle polling for unprinted tasks |
| **Edit Template...** | Drag-and-drop block editor with live preview |
| **Settings...** | Choose your task source, printer, and poll interval |

## Printer setup

1. Connect your thermal printer via USB
2. Install the manufacturer's CUPS driver (Epson provides `.pkg` installers)
3. Verify with `lpstat -p` — you should see your printer listed
4. Choose your printer under **Printer** in PrintDo Settings.

## Project structure

```
main.py                              # Entry point
src/
  gui/
    menu_bar.py                      # rumps menu bar app
    main_window.py                   # Task list window (Cocoa)
    template_editor.py               # Template editor window (WKWebView)
    editor_page.py                   # HTML/CSS/JS for drag-and-drop editor
    settings_window.py               # Settings window
    windows.py                       # Window factory that keeps closed windows alive
  task_card_generator/
    tasks.py                         # Task model shared by sources, templates, and print history
    sources.py                       # Task sources offered in Settings
    things.py                        # Things 3 AppleScript integration
    todoist.py                       # Todoist API integration
    keychain.py                      # Todoist API token in the macOS Keychain
    printing.py                      # One print pipeline for every print action
    template_engine.py               # Jinja2 template + block system
    webkit_renderer.py               # HTML to PNG via WKWebView
    html_generator.py                # Rendering wrapper with DPI metadata
    printer.py                       # CUPS printing + ESC/POS commands
    print_log.py                     # SQLite print history and settings
    config.py                        # App paths and defaults
    templates/default.html           # Default card template
tests/                               # Unit tests with a local Todoist server
```

## Configuration files

Stored in `~/Library/Application Support/PrintDo/`:

| File | Description |
|---|---|
| `printdo.db` | Print log and settings (SQLite) |
| `templates/blocks.json` | Block order, toggles, and style settings |
| `templates/custom.html` | Generated Jinja2 template from block config |

## License

MIT License — see [LICENSE](LICENSE) for details.
