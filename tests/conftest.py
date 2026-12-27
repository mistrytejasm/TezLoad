import os

import pytest

from tests.server.server import TestServer

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def private_home(tmp_path, monkeypatch):
    """No test may touch the user's real TezLoad data."""
    monkeypatch.setenv("TEZLOAD_HOME", str(tmp_path / "home"))


@pytest.fixture
def server():
    with TestServer() as srv:
        yield srv
