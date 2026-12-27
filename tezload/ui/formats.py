"""Choosing video and audio formats. No Qt here."""

from tezload.core.models import MediaFormat

QUALITIES = (4320, 2160, 1440, 1080, 720, 480, 360, 240, 144)
AUDIO_FORMATS = ("mp3", "m4a", "flac", "wav")
_LOSSLESS = ("flac", "alac", "wav", "pcm")


def group(formats, name: str) -> list[MediaFormat]:
    """One group, best quality first."""
    return sorted(
        (f for f in formats if f.group == name),
        key=lambda f: (f.height or 0, f.fps or 0, f.bitrate or 0, f.size or 0),
        reverse=True,
    )


def audio_choices(formats, video: MediaFormat | None = None) -> list[MediaFormat]:
    """All sound formats, the best partner for this video first.

    The original language comes before translated sound, and a sound with a known size before one
    without. A sound of the same family as the video comes next, because then the result stays an
    ordinary MP4 or WebM file.
    """
    sounds = [f for f in formats if f.group == "audio"]

    def main(sound: MediaFormat):
        note = sound.note.casefold()
        return ("original" in note, "default" in note, sound.bitrate or 0)

    # Only one copy of the main sound may be marked, so its language counts and not the mark.
    language = max(sounds, key=main).language if sounds else None

    def rank(sound: MediaFormat):
        note = sound.note.casefold()
        fits = video is None or _family(sound.ext) == _family(video.ext)
        return (
            "original" in note,
            sound.language == language,
            bool(sound.size),
            "default" in note,
            "drc" not in note,
            fits,
            sound.bitrate or 0,
            sound.size or 0,
        )

    return sorted(sounds, key=rank, reverse=True)


def _family(ext: str) -> str:
    return "webm" if ext in ("webm", "opus", "ogg") else "mp4"


def default_format(formats) -> MediaFormat | None:
    """The best picture up to 1080p, or else the smallest larger one, or else the best sound."""
    pictures = group(formats, "both") + group(formats, "video")
    if not pictures:
        return next(iter(audio_choices(formats)), None)
    normal = [f for f in pictures if (f.height or 0) <= 1080]
    if normal:
        return max(normal, key=lambda f: (f.height or 0, f.group == "both", f.fps or 0))
    return min(pictures, key=lambda f: f.height or 0)


def quality(item: MediaFormat) -> str:
    if item.group == "audio":
        return f"{item.bitrate:.0f} kbit/s" if item.bitrate else item.ext.upper()
    return f"{item.height}p" if item.height else item.note or item.id


def codec(name: str | None) -> str:
    """The short names that people know."""
    low = (name or "").lower()
    for start, shown in {
        "avc": "H.264",
        "h264": "H.264",
        "hev": "H.265",
        "hvc": "H.265",
        "h265": "H.265",
        "av01": "AV1",
        "av1": "AV1",
        "vp09": "VP9",
        "vp9": "VP9",
        "vp8": "VP8",
        "mp4a": "AAC",
        "aac": "AAC",
        "opus": "Opus",
        "vorbis": "Vorbis",
        "ac-3": "AC-3",
        "ec-3": "E-AC-3",
        "flac": "FLAC",
        "mp3": "MP3",
    }.items():
        if low.startswith(start):
            return shown
    return name or ""


def codecs(item: MediaFormat) -> str:
    return " + ".join(filter(None, (codec(item.video_codec), codec(item.audio_codec))))


def describe(picked, convert: str | None = None) -> str:
    """One line for the formats that were picked, for example "1080p60 · MP4 · H.264 + AAC"."""
    first = picked[0]
    fps = f"{first.fps:.0f}" if first.height and (first.fps or 0) > 31 else ""
    names = " + ".join(filter(None, map(codecs, picked)))
    parts = [quality(first) + fps, first.hdr, first.ext.upper(), names]
    text = " · ".join(dict.fromkeys(filter(None, parts)))
    return f"{text} \N{RIGHTWARDS ARROW} {convert.upper()}" if convert else text


def is_lossless(item: MediaFormat) -> bool:
    return (item.audio_codec or item.ext).lower().startswith(_LOSSLESS)
