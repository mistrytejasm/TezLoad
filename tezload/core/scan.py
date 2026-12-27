"""Optional virus scan of a finished file with Microsoft Defender."""

import asyncio
import os
import subprocess
from pathlib import Path

from tezload import config


def find_scanner() -> Path | None:
    if not config.WINDOWS:
        return None  # the setting is not shown there
    platform = Path(os.environ.get("ProgramData", "C:/ProgramData"))
    versions = platform / "Microsoft" / "Windows Defender" / "Platform"
    try:
        found = sorted(
            versions.glob("*/MpCmdRun.exe"),
            key=lambda p: [int(n) if n.isdigit() else 0 for n in p.parent.name.split(".")],
        )
    except OSError:
        found = []
    fallback = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
    fallback = fallback / "Windows Defender" / "MpCmdRun.exe"
    return found[-1] if found else fallback if fallback.exists() else None


async def scan(path: Path, scanner: Path | None = None) -> tuple[bool | None, str]:
    """(True, ...) clean, (False, ...) threat found, (None, ...) could not scan."""
    scanner = scanner or find_scanner()
    if scanner is None:
        return None, "Microsoft Defender was not found on this PC"
    try:
        process = await asyncio.create_subprocess_exec(
            str(scanner),
            *("-Scan", "-ScanType", "3", "-File", str(path), "-DisableRemediation"),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=0x08000000 if config.WINDOWS else 0,
        )
    except OSError:
        return None, "Microsoft Defender could not be started"
    try:
        async with asyncio.timeout(600):
            output = (await process.communicate())[0].decode(errors="replace").lower()
    except TimeoutError:
        return None, "The virus scan took too long"
    finally:
        if process.returncode is None:
            process.kill()
    if process.returncode == 0:
        return True, "No threats found"
    # 2 means "threat found" but also "the scan failed", so the text must confirm it.
    if process.returncode == 2 and "threat" in output and "found no threats" not in output:
        return False, "Microsoft Defender found a threat in this file"
    return None, "Microsoft Defender could not scan this file"
