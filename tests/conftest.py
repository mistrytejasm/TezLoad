import os

import pytest

from tests.server.server import TestServer

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def private_home(tmp_path, monkeypatch):
    """No test may touch the user's real TezLoad data or the real Downloads folder."""
    from tezload import config

    monkeypatch.setenv("TEZLOAD_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(config, "default_download_dir", lambda: tmp_path / "Downloads")


@pytest.fixture
def server():
    with TestServer() as srv:
        yield srv


@pytest.fixture(autouse=True)
def no_real_power_or_startup(monkeypatch):
    """A test must never put this PC to sleep, shut it down or change its startup programs."""
    from tezload.core import power, startup

    def forbidden(*args, **kwargs):
        raise AssertionError("a test tried to change the real PC")

    monkeypatch.setattr(power, "run", forbidden)
    real = startup.set_start_with_windows
    monkeypatch.setattr(
        startup,
        "set_start_with_windows",
        lambda on, key=None: real(on, key) if key else forbidden(),
    )

    from tezload.ipc import registration

    for name in ("register", "unregister"):
        original = getattr(registration, name)

        def guarded(*args, original=original, **kwargs):
            if kwargs.get("root", registration.ROOT) == registration.ROOT:
                forbidden()
            return original(*args, **kwargs)

        monkeypatch.setattr(registration, name, guarded)
