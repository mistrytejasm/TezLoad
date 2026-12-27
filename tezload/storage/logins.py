"""Saved logins for sites and proxies, kept in Windows Credential Manager.

Each login belongs to one exact origin (such as https://example.com:443), so a password saved
for a secure site is never sent to an insecure page or to a different server.
"""

import keyring
import keyring.errors

from tezload.branding import APP_NAME
from tezload.core.models import Credentials


def _service(origin: str) -> str:
    return f"{APP_NAME}:{origin}"


def save_login(origin: str, login: Credentials) -> None:
    delete_login(origin)
    keyring.set_password(_service(origin), login.username, login.password)


def find_login(origin: str) -> Credentials | None:
    found = keyring.get_credential(_service(origin), None)
    return Credentials(found.username, found.password) if found else None


def delete_login(origin: str) -> bool:
    found = keyring.get_credential(_service(origin), None)
    if found is None:
        return False
    keyring.delete_password(_service(origin), found.username)
    return True
