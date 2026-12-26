import asyncio
import contextlib
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.source.source_probe import (
    async_probe_source,
)

from ..fake_ffmpeg import FakeFfmpeg
from ..installation import FULL_HD, SOUND, eventually

MODULE = "custom_components.homekit_secure_video.source.source_probe"
SOURCE = "rtsp://viewer:example@192.0.2.10/live"
UNKNOWN = HomeKitSecureVideoSourceProfile()


@pytest.fixture
def ffmpeg(tmp_path):
    return FakeFfmpeg(tmp_path)


async def test_the_camera_is_described(ffmpeg):
    ffmpeg.sends([FULL_HD, SOUND])

    profile = await async_probe_source(str(ffmpeg.path), SOURCE)

    assert (profile.video_codec, profile.width, profile.height) == ("h264", 1920, 1080)
    assert profile.audio_codec == "aac"
    assert ffmpeg.probes_running == []


@pytest.mark.parametrize(
    ("ffmpeg_binary", "expected"),
    [
        ("/usr/bin/ffmpeg", "/usr/bin/ffprobe"),
        ("/usr/lib/jellyfin-ffmpeg/ffmpeg", "/usr/lib/jellyfin-ffmpeg/ffprobe"),
        ("ffmpeg", "ffprobe"),
    ],
)
async def test_the_probe_runs_the_ffprobe_beside_the_configured_ffmpeg(
    ffmpeg_binary, expected
):
    create_subprocess = AsyncMock(side_effect=FileNotFoundError)
    with patch("asyncio.create_subprocess_exec", create_subprocess):
        await async_probe_source(ffmpeg_binary, SOURCE)

    assert create_subprocess.call_args.args[0] == expected


@pytest.mark.parametrize(
    ("source", "expected"), [(SOURCE, True), ("http://192.0.2.10/live", False)]
)
async def test_only_an_rtsp_source_is_asked_over_tcp(source, expected):
    create_subprocess = AsyncMock(side_effect=FileNotFoundError)
    with patch("asyncio.create_subprocess_exec", create_subprocess):
        await async_probe_source("ffmpeg", source)

    assert ("-rtsp_transport" in create_subprocess.call_args.args) is expected


async def test_a_missing_ffprobe_is_an_unknown_camera(tmp_path, caplog):
    profile = await async_probe_source(str(tmp_path / "ffmpeg"), SOURCE)

    assert profile == UNKNOWN
    assert "Failed to start ffprobe" in caplog.text


async def test_a_camera_that_does_not_answer_is_given_up(ffmpeg, caplog):
    ffmpeg.sends([], hangs=True)

    with patch(f"{MODULE}.PROBE_TIMEOUT_SECONDS", 0.5):
        profile = await async_probe_source(str(ffmpeg.path), SOURCE)

    assert profile == UNKNOWN
    assert "timed out" in caplog.text
    assert ffmpeg.probes_running == []


async def test_a_cancelled_probe_leaves_no_process(ffmpeg):
    ffmpeg.sends([], hangs=True)
    probe = asyncio.create_task(async_probe_source(str(ffmpeg.path), SOURCE))
    await eventually(lambda: ffmpeg.probes_started)

    probe.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await probe

    assert probe.cancelled()
    assert ffmpeg.probes_running == []


def test_the_limit_leaves_time_for_a_slow_camera():
    from custom_components.homekit_secure_video.source import source_probe

    assert source_probe.PROBE_TIMEOUT_SECONDS == 15
