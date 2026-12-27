"""A small command line for the engine. Try: python -m tezload.cli add <link>"""

import argparse
import asyncio
import getpass
import re
import sqlite3
import sys
from pathlib import Path

from tezload import config
from tezload.branding import APP_NAME
from tezload.core import events as ev
from tezload.core.instance import AlreadyRunning, InstanceLock
from tezload.core.manager import DownloadManager
from tezload.core.models import Credentials, Download, RequestContext, Status
from tezload.engine.config import EngineConfig
from tezload.engine.errors import DownloadError
from tezload.engine.net import origin
from tezload.ipc.protocol import ProtocolError, check_url
from tezload.storage import logins
from tezload.storage.db import open_database
from tezload.storage.repositories import DownloadStore


def parse_size(text: str) -> int:
    """500K, 2M and 1.5G are per second; 0 means no limit."""
    found = re.fullmatch(r"(\d+(?:\.\d+)?)([KMG]?)B?", text.strip(), re.I)
    if not found:
        raise argparse.ArgumentTypeError("use a number such as 500K or 2M")
    power = " KMG".index(found[2].upper() or " ")
    return int(float(found[1]) * 1024**power)


def show_size(count: float | None) -> str:
    if count is None:
        return "?"
    for unit in ("B", "KB", "MB", "GB"):
        if count < 1024 or unit == "GB":
            return f"{count:.0f} {unit}" if unit == "B" else f"{count:.1f} {unit}"
        count /= 1024


def show_event(event: ev.Event) -> None:
    match event:
        case ev.ProgressChanged():
            total = event.total_bytes
            share = f"{event.done_bytes / total:6.1%}" if total else "     ?"
            eta = f"{event.eta_seconds:.0f}s left" if event.eta_seconds is not None else ""
            line = (
                f"{share}  {show_size(event.done_bytes)} of {show_size(total)}  "
                f"{show_size(event.speed)}/s  {event.connections} connections  {eta}"
            )
            print(f"\r{line:<78}", end="", flush=True)
        case ev.ResumeUnavailable():
            print("Note: this server does not support resume. Pausing means starting again.")
        case ev.StatusChanged(error_text=text) if text:
            print(f"\nStopped: {text}")


def arguments() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tezload.cli", description=f"{APP_NAME} command line")
    commands = parser.add_subparsers(dest="command", required=True)

    def runs(name, text):
        sub = commands.add_parser(name, help=text)
        sub.add_argument("--limit", type=parse_size, help="speed limit, for example 500K or 2M")
        sub.add_argument("--proxy", help="http://host:port or socks5://host:port")
        return sub

    add = runs("add", "download a link")
    add.add_argument("url")
    add.add_argument("-o", "--folder", type=Path, default=None)
    add.add_argument("-n", "--name", default="", help="file name")
    add.add_argument("-c", "--connections", type=int, choices=range(1, 33), default=8, metavar="N")
    add.add_argument("--checksum", help="expected MD5 or SHA-256")
    add.add_argument("--user", help="user name; the password is asked for")
    for name, text in (
        ("resume", "continue a paused or failed download"),
        ("restart", "start a download again from zero"),
        ("refresh", "give a new link for an expired one, then continue"),
    ):
        sub = runs(name, text)
        sub.add_argument("id", type=int)
        if name == "refresh":
            sub.add_argument("url")
    commands.add_parser("list", help="show all downloads")
    remove = commands.add_parser("remove", help="remove a download from the list")
    remove.add_argument("id", type=int)
    remove.add_argument("--delete-file", action="store_true")
    login = commands.add_parser("login", help="save a login in the password store of this PC")
    login.add_argument("site", help="for example https://example.com")
    login.add_argument("--user")
    login.add_argument("--forget", action="store_true")
    return parser


def show_list() -> int:
    db = open_database(config.database_path())
    try:
        for item in DownloadStore(db).all():
            size = f"{show_size(item.done_bytes)} of {show_size(item.total_bytes)}"
            print(f"{item.id:>4}  {item.status:<12} {size:<22} {item.file_name or '(no name yet)'}")
            if item.error_text:
                print(f"      {item.error_text}")
    finally:
        db.close()
    return 0


def change_login(args) -> int:
    site = origin(check_url(args.site))
    if args.forget:
        print("Login removed." if logins.delete_login(site) else "No login was saved.")
        return 0
    user = args.user or input("User name: ")
    logins.save_login(site, Credentials(user, getpass.getpass("Password: ")))
    print(f"Login saved for {site}")
    return 0


async def run_download(args) -> int:
    db = open_database(config.database_path())
    engine = EngineConfig(proxy=getattr(args, "proxy", None))
    manager = DownloadManager(DownloadStore(db), show_event, engine, logins.find_login)
    try:
        manager.set_speed_limit(getattr(args, "limit", None))
        if args.command == "add":
            context = RequestContext()
            if args.user:
                context.credentials = Credentials(args.user, getpass.getpass("Password: "))
            folder = args.folder or config.default_download_dir()
            item = Download(args.url, args.name, str(folder))
            item.max_connections, item.checksum = args.connections, args.checksum
            args.id = await manager.add(item, context)
            print(f"Download number {args.id}. Press Ctrl+C to pause.")
        elif args.id not in manager.items:
            print(f"There is no download with number {args.id}.")
            return 1
        elif args.command == "remove":
            await manager.remove(args.id, args.delete_file)
            print("Removed.")
            return 0
        elif args.command == "resume":
            await manager.resume(args.id)
        elif args.command == "restart":
            await manager.restart(args.id)
        elif args.command == "refresh":
            await manager.refresh_link(args.id, args.url)
        status = await manager.wait(args.id)
        if status is Status.COMPLETED:
            item = manager.items[args.id]
            print(f"\nFinished: {Path(item.save_dir) / item.file_name}")
        return 0 if status is Status.COMPLETED else 1
    except asyncio.CancelledError:
        await manager.close()
        if getattr(args, "id", None):
            print(f"\nPaused. Continue with: python -m tezload.cli resume {args.id}")
        return 130
    finally:
        await manager.close()
        db.close()


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")  # an unusual file name must not stop a download
    args = arguments().parse_args(argv)
    try:
        if getattr(args, "proxy", None):
            if not re.match(r"(https?|socks5h?)://[^/]", args.proxy, re.I):
                print("The proxy must look like http://host:port or socks5://host:port")
                return 2
        if args.command == "list":
            return show_list()
        if args.command == "login":
            return change_login(args)
        with InstanceLock(config.data_dir() / "engine.lock"):
            return asyncio.run(run_download(args))
    except AlreadyRunning:
        print(f"{APP_NAME} is already running. Wait for it, or pause it first.")
    except (DownloadError, ProtocolError) as err:
        print(f"Error: {err.message}")
    except sqlite3.Error:
        print("Error: the download list could not be opened.")
    except KeyboardInterrupt:
        return 130
    return 1


if __name__ == "__main__":
    sys.exit(main())
