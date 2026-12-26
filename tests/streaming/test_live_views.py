import asyncio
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


def tasks_of(views):
    """Return the work of the views that are opening."""
    return list(views._openings.values())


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


async def test_opening_a_session_again_replaces_its_view(views):
    first, second = FakeProcess(), FakeProcess()
    session = _session()
    with patch(SPAWN, AsyncMock(side_effect=[first, second])):
        await views.async_open(session, REQUEST)
        await views.async_open(session, REQUEST)

    assert first.requests == ["terminate"]
    assert second.requests == []
    assert views.is_any_running


@pytest.mark.parametrize("is_open", [True, False])
@pytest.mark.parametrize("quick_starts", [2, 3, 5])
async def test_quick_starts_of_a_session_leave_one_view(views, quick_starts, is_open):
    processes = []

    async def spawn(*_arguments, **_options):
        await asyncio.sleep(0.01)
        processes.append(FakeProcess())
        return processes[-1]

    session = _session()
    with patch(SPAWN, spawn):
        if is_open:
            await views.async_open(session, REQUEST)
        starts = [
            asyncio.create_task(views.async_open(session, REQUEST))
            for _ in range(quick_starts)
        ]
        async with asyncio.timeout(5):
            answers = await asyncio.gather(*starts)

    assert all(answers)
    assert views.is_any_running
    assert [process.returncode for process in processes].count(None) == 1

    await views.async_close(session)
    assert None not in [process.returncode for process in processes]


async def test_a_stop_ends_every_start_that_came_before_it(views, source):
    source.async_usable_address.side_effect = asyncio.Event().wait
    session = _session()
    starts = [asyncio.create_task(views.async_open(session, REQUEST)) for _ in range(3)]
    await asyncio.sleep(0)

    async with asyncio.timeout(5):
        await views.async_close(session)
        await asyncio.gather(*starts)

    assert views._openings == {}


async def test_a_view_closed_right_when_it_opened_is_answered_first(views, source):
    """The view is there, but HAP-python does not know yet that it is."""
    address = asyncio.Event()

    async def resolve():
        await address.wait()
        return "rtsp://camera/stream"

    source.async_usable_address.side_effect = resolve
    session = _session()
    process = FakeProcess()
    order = []

    async def open_view():
        assert await views.async_open(session, REQUEST)
        order.append("answered")

    async def close_view():
        await views.async_close(session)
        order.append("closed")

    with patch(SPAWN, AsyncMock(return_value=process)):
        opening = create_task(open_view(), "open")
        closing = []
        [work] = tasks_of(views)
        work.add_done_callback(
            lambda _: closing.append(create_task(close_view(), "close"))
        )
        address.set()
        async with asyncio.timeout(5):
            await opening
            await asyncio.gather(*closing)

    assert order == ["answered", "closed"]
    assert process.requests == ["terminate"]


async def test_the_controller_is_answered_before_a_called_off_view_is_closed(
    views, source
):
    """HAP-python would otherwise free the slot first, and take it for good after."""
    source.async_usable_address.side_effect = asyncio.Event().wait
    session = _session()
    order = []

    async def open_view():
        assert await views.async_open(session, REQUEST)
        order.append("answered")

    opening = asyncio.create_task(open_view())
    await asyncio.sleep(0)
    await views.async_close(session)
    order.append("closed")
    await opening

    assert order == ["answered", "closed"]
    assert not views.is_any_running


async def test_a_controller_that_gives_up_leaves_nothing_opening(views, source):
    source.async_usable_address.side_effect = asyncio.Event().wait
    opening = asyncio.create_task(views.async_open(_session(), REQUEST))
    await asyncio.sleep(0)

    opening.cancel()
    await asyncio.gather(opening, return_exceptions=True)
    await asyncio.sleep(0)

    assert opening.cancelled()
    assert views._openings == {}


async def test_stopping_ends_every_view_and_refuses_new_ones(views, source):
    processes = [FakeProcess(), FakeProcess()]
    with patch(SPAWN, AsyncMock(side_effect=processes)):
        await views.async_open(_session(), REQUEST)
        await views.async_open(_session(), REQUEST)
    source.async_usable_address.side_effect = asyncio.Event().wait
    opening = asyncio.create_task(views.async_open(_session(), REQUEST))
    await asyncio.sleep(0)

    await views.async_stop()
    await opening

    assert [process.requests for process in processes] == [["terminate"]] * 2
    assert not views.is_any_running
    assert not await views.async_open(_session(), REQUEST)


async def test_views_that_ignore_the_request_take_as_long_as_one(views):
    processes = [FakeProcess(ignores=("terminate",)) for _ in range(8)]
    with patch(SPAWN, AsyncMock(side_effect=processes)):
        for _ in processes:
            await views.async_open(_session(), REQUEST)

    started = asyncio.get_running_loop().time()
    with patch(
        "custom_components.homekit_secure_video.ffmpeg.process_end.TERMINATE_SECONDS",
        0.1,
    ):
        await views.async_stop()

    assert asyncio.get_running_loop().time() - started < 0.4
    assert {process.returncode for process in processes} == {-9}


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
