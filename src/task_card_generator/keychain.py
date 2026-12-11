"""Store the Todoist API token in the macOS Keychain."""

import re
import subprocess
from typing import Optional

SERVICE = "com.printdo.app"
ACCOUNT = "todoist-api-token"


def read_todoist_token() -> Optional[str]:
    try:
        result = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-s", SERVICE, "-a", ACCOUNT, "-w"],
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def save_todoist_token(token: str) -> None:
    token = token.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", token):
        raise ValueError("Use only letters, numbers, underscores, or hyphens.")

    # Passing the command over stdin keeps the token out of the process arguments.
    command = f"add-generic-password -U -s {SERVICE} -a {ACCOUNT} -w {token}\n"
    failure_message = "Could not save the Todoist API token in Keychain."
    try:
        result = subprocess.run(
            ["/usr/bin/security", "-i"],
            input=command,
            capture_output=True,
            text=True,
        )
    except OSError:
        raise RuntimeError(failure_message) from None
    if result.returncode != 0:
        raise RuntimeError(failure_message)
