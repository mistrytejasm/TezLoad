"""Test videos made with ffmpeg test patterns. Made once, then kept in tests/media_cache."""

import os
import shutil
import subprocess
from pathlib import Path

from tezload import config

ROOT = Path(__file__).resolve().parents[2]
TOOLS = Path(os.environ.get("TEZLOAD_TOOLS") or ROOT / "tools" / "bin")
CACHE = ROOT / "tests" / "media_cache" / "v1"
HEIGHTS = {144: 256, 288: 512, 432: 768}  # all exactly 16:9, as DASH needs
SECONDS = 6

SUBTITLES = """WEBVTT

00:00:00.500 --> 00:00:02.000
Hello from the test

00:00:02.500 --> 00:00:05.000
Second line
"""


def ffmpeg(*args: str, cwd: Path) -> None:
    done = subprocess.run(
        [str(TOOLS / config.program("ffmpeg")), "-hide_banner", "-loglevel", "error", "-y", *args],
        cwd=cwd,
        capture_output=True,
        timeout=50,
        stdin=subprocess.DEVNULL,
    )
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")


def _source(folder: Path) -> None:
    """One file with three video sizes and one sound track, with a key frame every second."""
    inputs = ["-f", "lavfi", "-i", f"testsrc2=size=768x432:rate=25:duration={SECONDS}"]
    inputs += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={SECONDS}:sample_rate=48000"]
    split = "[0:v]split=3" + "".join(f"[s{h}]" for h in HEIGHTS)
    scale = [f"[s{h}]scale={w}:{h},setsar=1[v{h}]" for h, w in HEIGHTS.items()]
    args = [*inputs, "-filter_complex", ";".join([split, *scale])]
    for height in HEIGHTS:
        args += ["-map", f"[v{height}]"]
    args += ["-map", "1:a", "-c:v", "libopenh264", "-g", "25", "-c:a", "aac", "-b:a", "96k"]
    for number, height in enumerate(HEIGHTS):
        args += [f"-b:v:{number}", f"{height * 3}k"]
    ffmpeg(*args, "source.mp4", cwd=folder)


def _hls(folder: Path) -> None:
    out = folder / "hls"
    out.mkdir()
    streams = " ".join(f"v:{n},agroup:snd,name:v{h}" for n, h in enumerate(HEIGHTS))
    ffmpeg(
        *["-i", "../source.mp4", "-map", "0:v", "-map", "0:a", "-c", "copy", "-f", "hls"],
        *["-hls_time", "1", "-hls_playlist_type", "vod", "-master_pl_name", "raw.m3u8"],
        *["-var_stream_map", f"{streams} a:0,agroup:snd,name:snd,default:yes,language:en"],
        *["-hls_segment_filename", "%v_%03d.ts", "%v.m3u8"],
        cwd=out,
    )
    raw = (out / "raw.m3u8").read_text()
    subs = '#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="subs",NAME="English",LANGUAGE="en",URI="en.m3u8"'
    lines = []
    for line in raw.splitlines():
        lines.append(line + ',SUBTITLES="subs"' if line.startswith("#EXT-X-STREAM-INF") else line)
    lines.insert(2, subs)
    (out / "master.m3u8").write_text("\n".join(lines) + "\n")
    (out / "en.vtt").write_text(SUBTITLES)
    (out / "en.m3u8").write_text(
        f"#EXTM3U\n#EXT-X-TARGETDURATION:{SECONDS}\n#EXTINF:{SECONDS},\nen.vtt\n#EXT-X-ENDLIST\n"
    )
    # The same video, but marked as protected by a DRM system.
    key = (
        '#EXT-X-KEY:METHOD=SAMPLE-AES,URI="skd://key",'
        'KEYFORMAT="com.apple.streamingkeydelivery",KEYFORMATVERSIONS="1"'
    )
    text = (out / "v288.m3u8").read_text().replace("#EXTINF", key + "\n#EXTINF", 1)
    (out / "protected.m3u8").write_text(text)


def _dash(folder: Path) -> None:
    out = folder / "dash"
    out.mkdir()
    ffmpeg(
        *["-i", "../source.mp4", "-map", "0:v", "-map", "0:a", "-c", "copy", "-f", "dash"],
        *["-seg_duration", "1", "-adaptation_sets", "id=0,streams=v id=1,streams=a", "main.mpd"],
        cwd=out,
    )


def _plain(folder: Path) -> None:
    out = folder / "plain"
    out.mkdir()
    one = ["-i", "../source.mp4", "-map", "0:v:1", "-map", "0:a", "-c", "copy"]
    ffmpeg(*one, "-movflags", "+faststart", "both.mp4", cwd=out)
    vp8 = ["-c:v", "libvpx", "-deadline", "realtime", "-b:v", "300k", "-c:a", "libopus"]
    ffmpeg("-i", "both.mp4", *vp8, "both.webm", cwd=out)
    ffmpeg("-i", "both.mp4", "-frames:v", "1", "-update", "1", "cover.jpg", cwd=out)
    (out / "en.vtt").write_text(SUBTITLES)


def make_samples() -> Path:
    if not CACHE.exists():
        work = CACHE.with_name(f"making-{os.getpid()}")
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        for step in (_source, _hls, _dash, _plain):
            step(work)
        work.rename(CACHE)
    return CACHE


def page(base: str, video: str = "both.mp4", title: str = "Test video") -> bytes:
    """A web page with one video, a title and a picture."""
    return f"""<!doctype html><html><head><title>{title}</title>
<meta property="og:title" content="{title}"><meta property="og:image" content="{base}/cover.jpg">
</head><body><video><source src="{base}/{video}">
<track kind="subtitles" srclang="en" src="{base}/en.vtt"></video></body></html>""".encode()
