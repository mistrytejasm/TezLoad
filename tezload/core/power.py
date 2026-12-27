"""Sleep and shut down. Only called after the countdown, and always replaced in tests."""

import ctypes
import os
import subprocess
from pathlib import Path

from tezload import config
from tezload.core.models import AfterAction


def run(action: AfterAction) -> None:
    if not config.WINDOWS:
        # systemd refuses when a program or another signed-in user blocks it. That is wanted.
        verb = {AfterAction.SHUTDOWN: "poweroff", AfterAction.SLEEP: "suspend"}.get(action)
        if verb:
            subprocess.run(["systemctl", verb], check=True, env=config.outside_env())
    elif action is AfterAction.SHUTDOWN:
        # Without /f, Windows still lets the user save open documents.
        program = Path(os.environ["SystemRoot"]) / "System32" / "shutdown.exe"
        subprocess.run([str(program), "/s", "/t", "0"], check=True, creationflags=0x08000000)
    elif action is AfterAction.SLEEP:
        ctypes.WinDLL("powrprof").SetSuspendState(False, False, False)
