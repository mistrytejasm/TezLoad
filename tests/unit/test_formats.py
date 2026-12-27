import pytest

from tezload.core.models import ErrorCode
from tezload.engine.errors import DownloadError
from tezload.media.formats import explain, media_info, split_entry


def video(**extra):
    base = {"format_id": "v", "ext": "mp4", "vcodec": "avc1.64", "acodec": "none", "height": 1080}
    return base | extra


SITE = {
    "title": "A video",
    "duration": 100,
    "formats": [
        {"format_id": "sb0", "ext": "mhtml", "vcodec": "none", "acodec": "none", "height": 90},
        {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "abr": 128,
         "filesize": 1_600_000, "language": "en"},
        {"format_id": "18", "ext": "mp4", "vcodec": "avc1.42", "acodec": "mp4a.40.2",
         "height": 360, "width": 640, "fps": 25, "filesize_approx": 5000},
        video(format_id="137", width=1920, fps=30, tbr=4000, filesize=50_000_000),
        video(format_id="313", ext="webm", vcodec="vp9.2", height=2160, fps=60,
              dynamic_range="HDR10", tbr=8000),
        video(format_id="drm", has_drm=True, height=4320),
        video(format_id="perhaps", has_drm="maybe", height=4320),
    ],
    "subtitles": {"en": [{"ext": "vtt", "name": "English"}], "live_chat": [{"ext": "json"}]},
    "automatic_captions": {"hi": [{"ext": "vtt", "name": "Hindi"}]},
}  # fmt: skip


def refused(info) -> DownloadError:
    with pytest.raises(DownloadError) as caught:
        media_info(info, "http://site/x")
    return caught.value


def test_only_real_formats_in_the_right_groups():
    formats = media_info(SITE, "http://site/x").formats
    assert [(f.group, f.id) for f in formats] == [
        ("both", "18"),
        ("video", "313"),
        ("video", "137"),
        ("audio", "140"),
    ]


def test_format_details_and_sizes():
    by_id = {f.id: f for f in media_info(SITE, "http://site/x").formats}
    full = by_id["137"]
    assert (full.height, full.width, full.fps, full.video_codec) == (1080, 1920, 30, "avc1.64")
    assert (full.audio_codec, full.hdr, full.size, full.size_is_guess) == (
        None, None, 50_000_000, False)  # fmt: skip
    assert (by_id["18"].size, by_id["18"].size_is_guess) == (5000, True)
    # Worked out from 8000 kbit/s for 100 seconds.
    assert (by_id["313"].size, by_id["313"].size_is_guess) == (100_000_000, True)
    assert by_id["313"].hdr == "HDR10"
    assert (by_id["140"].bitrate, by_id["140"].language) == (128, "en")


def test_unknown_details_stay_unknown():
    info = {"title": "x", "formats": [{"format_id": "mp4", "ext": "mp4", "url": "http://a/b"}]}
    only = media_info(info, "u").formats[0]
    assert (only.group, only.height, only.size, only.video_codec) == ("both", None, None, None)
    info["formats"][0]["ext"] = "mp3"
    assert media_info(info, "u").formats[0].group == "audio"


def test_broken_values_do_not_crash():
    odd = video(height="big", fps=float("nan"), filesize=-4, tbr="x", format_note=["a"])
    only = media_info({"title": None, "formats": [odd, None, {}]}, "u").formats
    assert (len(only), only[0].height, only[0].fps, only[0].size) == (1, None, None, None)


def test_subtitles():
    subs = media_info(SITE, "u").subtitles
    assert [(s.language, s.name, s.automatic) for s in subs] == [
        ("en", "English", False),
        ("hi", "Hindi", True),
    ]


def test_drm_is_refused():
    text = "This video is protected and can't be downloaded"
    for info in (
        {"title": "x", "formats": [video(has_drm=True)]},
        {"title": "x", "formats": [], "_has_drm": True},
    ):
        err = refused(info)
        assert (err.code, err.message) == (ErrorCode.PROTECTED, text)


@pytest.mark.parametrize("state", [{"is_live": True}, {"live_status": "is_upcoming"}])
def test_live_is_refused(state):
    err = refused({"title": "x", "formats": [video()], **state})
    assert err.code is ErrorCode.UNSUPPORTED and "live" in err.message.lower()


def test_no_formats():
    assert refused({"title": "x", "formats": []}).code is ErrorCode.UNSUPPORTED


def test_playlist_entries_keep_their_own_address_or_number():
    info = {
        "_type": "playlist",
        "title": "List",
        "webpage_url": "https://site/list",
        "entries": [
            {"_type": "url", "url": "https://site/1", "title": "One", "duration": 5},
            None,
            {"_type": "url", "url": "file:///c:/secret", "title": None},
            {"title": "Inside the page", "webpage_url": "https://site/list", "formats": [video()]},
        ],
    }
    found = media_info(info, "https://site/list")
    assert [e.title for e in found.entries] == ["One", "Video 3", "Inside the page"]
    assert [split_entry(e.url) for e in found.entries] == [
        ("https://site/1", 1),
        ("https://site/list", 3),
        ("https://site/list", 4),
    ]
    assert found.formats == ()


def test_page_with_one_video_is_not_a_playlist():
    info = {"_type": "playlist", "title": "P", "entries": [{"title": "V", "formats": [video()]}]}
    found = media_info(info, "https://site/p")
    assert (found.entries, len(found.formats)) == ((), 1)


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("[generic] x: This video is DRM protected", ErrorCode.PROTECTED),
        ("The requested site is known to use DRM protection.", ErrorCode.PROTECTED),
        ("[youtube] a: Private video. Sign in if you've been granted access", ErrorCode.AUTH),
        ("[youtube] a: Sign in to confirm you're not a bot. Use --cookies", ErrorCode.AUTH),
        ("[vimeo] This video is only available for registered users", ErrorCode.AUTH),
        ("[youtube] a: Video unavailable. Removed by the uploader", ErrorCode.UNSUPPORTED),
        ("Unsupported URL: https://a.b/?token=SECRET", ErrorCode.UNSUPPORTED),
        ("[youtube] x: This live event will begin in 3 hours.", ErrorCode.UNSUPPORTED),
        ("[x] Requested format is not available", ErrorCode.UNSUPPORTED),
        ("[generic] Unable to download webpage: timed out", ErrorCode.NETWORK),
        ("unable to download video data: HTTP Error 403: Forbidden", ErrorCode.HTTP_STATUS),
        ("unable to write data: [Errno 28] No space left on device", ErrorCode.DISK_FULL),
        ("Postprocessing: ffmpeg not found", ErrorCode.TOOL),
        ("something new at https://a.b/?token=SECRET", ErrorCode.TOOL),
    ],
)  # fmt: skip
def test_error_texts(text, code):
    err = explain("WARNING: DRM formats skipped\nERROR: " + text)
    assert err.code is code
    assert "http" not in err.message and "SECRET" not in err.message


def test_words_inside_a_link_are_not_a_reason():
    err = explain("ERROR: [x] Unable to download https://a.b/drm/private-video: timed out")
    assert err.code is ErrorCode.NETWORK
