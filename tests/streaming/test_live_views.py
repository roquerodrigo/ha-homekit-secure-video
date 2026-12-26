from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.streaming import (
    HomeKitSecureVideoLiveViews,
    parse_stream_request,
)

from ..builders import FakeProcess, create_task
from ..installation import eventually
from .requests import AUDIO_REQUEST

REQUEST = parse_stream_request(AUDIO_REQUEST)
SPAWN = "asyncio.create_subprocess_exec"


@pytest.fixture
def source():
    return MagicMock(
        ffmpeg_binary="ffmpeg",
        entity_id="camera.porch",
        profile=HomeKitSecureVideoSourceProfile(video_codec="h264", audio_codec="aac"),
        async_usable_address=AsyncMock(return_value="rtsp://camera/stream"),
    )


@pytest.fixture
def happened():
    return []


@pytest.fixture
def make_views(source, happened):
    def make(**options):
        return HomeKitSecureVideoLiveViews(
            source,
            **{"reencode": True, "with_audio": True, **options},
            create_task=create_task,
            changed=lambda: happened.append("changed"),
            slot_freed=happened.append,
        )

    return make


@pytest.fixture
async def views(make_views):
    views = make_views()
    yield views
    await views.async_stop()


def _session(slot=3):
    return {"id": uuid4(), "stream_idx": slot}


async def test_a_view_is_opened_and_closed(views, happened):
    process = FakeProcess()
    session = _session()

    with patch(SPAWN, AsyncMock(return_value=process)):
        assert await views.async_open(session, REQUEST)
    assert views.is_any_running
    assert happened == ["changed"]

    await views.async_close(session)

    assert process.requests == ["terminate"]
    assert not views.is_any_running
    assert happened == ["changed", "changed"]


async def test_closing_a_view_nobody_opened_does_nothing(views, happened):
    await views.async_close(_session())

    assert happened == []


async def test_a_view_that_ends_on_its_own_frees_its_slot(views, happened):
    process = FakeProcess()
    with patch(SPAWN, AsyncMock(return_value=process)):
        await views.async_open(_session(slot=5), REQUEST)

    process.leave(0)
    await eventually(lambda: 5 in happened)

    assert happened == ["changed", 5, "changed"]
    assert not views.is_any_running


async def test_a_camera_that_is_not_available_opens_nothing(views, source, happened):
    source.async_usable_address.return_value = None

    assert not await views.async_open(_session(), REQUEST)

    assert happened == []


async def test_a_missing_ffmpeg_opens_nothing(views, happened):
    with patch(SPAWN, AsyncMock(side_effect=FileNotFoundError(2, "No such file"))):
        assert not await views.async_open(_session(), REQUEST)

    assert happened == []


@pytest.mark.parametrize(
    ("options", "argument", "expected"),
    [
        ({}, "libx264", True),
        ({"reencode": False}, "libx264", False),
        ({}, "libopus", True),
        ({"with_audio": False}, "libopus", False),
    ],
)
async def test_the_options_reach_ffmpeg(make_views, options, argument, expected):
    views = make_views(**options)

    with patch(SPAWN, AsyncMock(return_value=FakeProcess())) as spawn:
        await views.async_open(_session(), REQUEST)

    assert (argument in spawn.call_args.args) is expected
    await views.async_stop()
