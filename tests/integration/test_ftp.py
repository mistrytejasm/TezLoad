"""Feature A10: FTP with resume."""

import shutil
import ssl
import subprocess
import time
from pathlib import Path

import pytest

from tests.server.ftp import FtpServer
from tests.server.server import make_data
from tezload.core import events as ev
from tezload.core.models import ErrorCode, Status

DATA = make_data(2_000_000)


@pytest.fixture
def ftp():
    with FtpServer() as srv:
        srv.files["dir/my file.bin"] = DATA
        yield srv


LINK = "dir/my%20file.bin"


async def test_simple_and_login(rig, ftp):
    item = await rig.get(ftp.url(LINK))
    rig.check(item, DATA)
    assert item.file_name == "my file.bin"
    ftp.login = ("raj", "p@ss")
    bad = await rig.get(ftp.url(LINK))
    assert bad.error_code is ErrorCode.AUTH
    good = await rig.get(ftp.url(LINK, "raj:p%40ss@"))
    rig.check(good, DATA)
    assert "ss" not in good.url


async def test_pause_and_resume(rig, ftp):
    ftp.rate = 1_000_000
    item = await rig.add(ftp.url(LINK))
    for turn in (1, 2, 3):
        await rig.reach(item, turn * 300_000)
        await rig.manager.pause(item.id)
        assert item.status is Status.PAUSED
        await rig.manager.resume(item.id)
    ftp.rate = None
    await rig.manager.wait(item.id)
    rig.check(item, DATA)
    assert any(name == "REST" and int(value) > 1 for name, value in ftp.commands)


async def test_dropped_connection_continues(rig, ftp):
    ftp.drop_after, ftp.drop_times = 300_000, 3
    rig.check(await rig.get(ftp.url(LINK)), DATA)


async def test_changed_file(rig, ftp):
    ftp.rate = 500_000
    item = await rig.add(ftp.url(LINK))
    await rig.reach(item, 100_000)
    await rig.manager.pause(item.id)
    ftp.modified = "20260202120000"
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    assert item.error_code is ErrorCode.FILE_CHANGED


async def test_old_server_without_resume(rig, ftp):
    ftp.can_resume = ftp.has_size = False
    item = await rig.get(ftp.url(LINK))
    rig.check(item, DATA)
    assert rig.has(ev.ResumeUnavailable)


async def test_missing_file_and_line_breaks(rig, ftp):
    assert (await rig.get(ftp.url("no.bin"))).error_code is ErrorCode.HTTP_STATUS
    evil = await rig.get(ftp.url("a%0d%0aDELE%20b"))
    assert evil.error_code is ErrorCode.UNSUPPORTED
    assert not any(name == "DELE" for name, _ in ftp.commands)


async def test_speed_limit_and_proxy_rule(rig, ftp):
    began = time.monotonic()
    rig.check(await rig.get(ftp.url(LINK), speed_limit=1_000_000), DATA)
    assert 1.8 <= time.monotonic() - began <= 2.25
    rig.config.proxy = "http://127.0.0.1:9"
    count = len(ftp.commands)
    assert (await rig.get(ftp.url(LINK))).error_code is ErrorCode.UNSUPPORTED
    assert len(ftp.commands) == count


# ---- FTPS ----


@pytest.fixture(scope="module")
def certificate(tmp_path_factory):
    """A throwaway certificate for 127.0.0.1, made with the openssl that comes with Git."""
    folder = tmp_path_factory.mktemp("tls")
    git = shutil.which("git")
    tool = shutil.which("openssl") or next(
        (str(p) for p in Path(git or "").parents[1].glob("usr/bin/openssl.exe")), None
    )
    if not tool:
        pytest.skip("openssl is not available")
    names = ["-subj", "//CN=test" if tool.endswith(".exe") else "/CN=test"]
    subprocess.run(
        [tool, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", *names]
        + ["-addext", "subjectAltName=IP:127.0.0.1"]
        + ["-keyout", str(folder / "key.pem"), "-out", str(folder / "cert.pem")],
        check=True,
        capture_output=True,
    )
    return folder


@pytest.fixture
def ftps(certificate):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate / "cert.pem", certificate / "key.pem")
    with FtpServer(("raj", "pw"), context) as srv:
        srv.files["a.bin"] = DATA
        yield srv


def secure(srv):
    return srv.url("a.bin", "raj:pw@").replace("ftp://", "ftps://")


async def test_ftps_download_pause_and_resume(rig, ftps, certificate, monkeypatch):
    trusted = ssl.create_default_context(cafile=certificate / "cert.pem")
    monkeypatch.setattr("tezload.engine.ftp_task.tls_context", lambda: trusted)
    ftps.rate = 1_000_000
    item = await rig.add(secure(ftps))
    for turn in (1, 2, 3):
        await rig.reach(item, turn * 300_000)
        await rig.manager.pause(item.id)
        await rig.manager.resume(item.id)
    ftps.rate = None
    await rig.manager.wait(item.id)
    rig.check(item, DATA)
    assert ftps.encrypted_files >= 2
    names = [name for name, _ in ftps.commands]
    assert names.index("AUTH") < names.index("PASS")  # the password was sent encrypted


async def test_ftps_refuses_an_unknown_certificate(rig, ftps):
    item = await rig.get(secure(ftps))
    assert item.status is Status.FAILED and "certificate" in item.error_text
    assert "PASS" not in [name for name, _ in ftps.commands]
