"""Sleep and shut down. Only called after the countdown, and always replaced in tests."""

import ctypes
import os
import subprocess
from pathlib import Path

from tezload.core.models import AfterAction


def run(action: AfterAction) -> None:
    if action is AfterAction.SHUTDOWN:
        # Without /f, Windows still lets the user save open documents.
        program = Path(os.environ["SystemRoot"]) / "System32" / "shutdown.exe"
        subprocess.run([str(program), "/s", "/t", "0"], check=True, creationflags=0x08000000)
    elif action is AfterAction.SLEEP:
        ctypes.WinDLL("powrprof").SetSuspendState(False, False, False)
