import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)
from custom_components.homekit_secure_video.source import (
    HomeKitSecureVideoCameraSource,
)

MODULE = "custom_components.homekit_secure_video.source.camera_source"
ADDRESS = "rtsp://viewer:example@192.0.2.10/live"
UNKNOWN = HomeKitSecureVideoSourceProfile()
SILENT = HomeKitSecureVideoSourceProfile(video_codec="h264")
WITH_AUDIO = HomeKitSecureVideoSourceProfile(video_codec="h264", audio_codec="aac")


@pytest.fixture
def address():
    with patch(
        "homeassistant.components.camera.async_get_stream_source",
        AsyncMock(return_value=ADDRESS),
    ) as address:
        yield address


@pytest.fixture
def probe():
    with patch(f"{MODULE}.async_probe_source", AsyncMock(return_value=SILENT)) as probe:
        yield probe


@pytest.fixture
def make_source(hass, address, probe):
    def make(profile=None):
        return HomeKitSecureVideoCameraSource(hass, "ffmpeg", "camera.porch", profile)

    return make


async def test_the_address_is_the_one_of_the_camera(make_source, address):
    assert await make_source().async_usable_address() == ADDRESS
    assert address.call_args.args[1] == "camera.porch"


@pytest.mark.parametrize(
    "refusal",
    [
        {"side_effect": HomeAssistantError(f"refused {ADDRESS}")},
        {"side_effect": RuntimeError("rtsp://viewer:example 2@192.0.2.10")},
        {"return_value": None},
    ],
)
async def test_only_the_first_refusal_of_an_outage_is_a_warning(
    make_source, address, caplog, refusal
):
    source = make_source()
    address.configure_mock(**refusal)

    assert await source.async_usable_address() is None
    assert await source.async_usable_address() is None
    address.configure_mock(side_effect=None, return_value=ADDRESS)
    assert await source.async_usable_address() == ADDRESS
    address.configure_mock(**refusal)
    assert await source.async_usable_address() is None

    levels = [
        record.levelname
        for record in caplog.records
        if "camera.porch" in record.message
    ]
    assert levels == ["WARNING", "DEBUG", "WARNING"]
    assert "example" not in caplog.text


async def test_a_camera_that_never_tells_its_address_is_not_available(
    make_source, address
):
    async def never(*_arguments):
        await asyncio.Event().wait()

    address.side_effect = never
    with (
        patch(f"{MODULE}.ADDRESS_TIMEOUT_SECONDS", 0.01),
        pytest.raises(HomeAssistantError),
    ):
        await make_source().async_address()


async def test_identifying_a_camera_keeps_what_it_sends(make_source, probe):
    source = make_source(WITH_AUDIO)

    assert await source.async_identify()

    assert source.profile == SILENT


async def test_a_camera_that_does_not_answer_keeps_its_last_profile(make_source, probe):
    probe.return_value = UNKNOWN
    source = make_source(WITH_AUDIO)

    assert await source.async_identify()

    assert source.profile == WITH_AUDIO


async def test_a_camera_without_a_stream_is_unknown(make_source, address, probe):
    address.return_value = None
    source = make_source(WITH_AUDIO)

    assert not await source.async_identify()

    assert source.profile == UNKNOWN
    probe.assert_not_awaited()


async def test_a_known_camera_is_not_probed_for_its_audio(make_source, probe):
    assert await make_source(WITH_AUDIO).async_has_audio(ADDRESS)
    assert not await make_source(SILENT).async_has_audio(ADDRESS)

    probe.assert_not_awaited()


async def test_a_camera_that_was_unreachable_is_probed_again(make_source, probe):
    probe.return_value = WITH_AUDIO
    source = make_source()

    assert await source.async_has_audio(ADDRESS)
    assert await source.async_has_audio(ADDRESS)

    probe.assert_awaited_once()
    assert source.profile == WITH_AUDIO


async def test_a_failed_probe_is_not_repeated_right_away(make_source, probe):
    probe.return_value = UNKNOWN
    source = make_source()

    assert not await source.async_has_audio(ADDRESS)
    assert not await source.async_has_audio(ADDRESS)
    probe.assert_awaited_once()

    with patch(f"{MODULE}.PROBE_RETRY_SECONDS", 0):
        assert not await source.async_has_audio(ADDRESS)
    assert probe.await_count == 2


async def test_probing_for_the_diagnostics_changes_nothing(make_source, address, probe):
    source = make_source(WITH_AUDIO)

    assert await source.async_probe() == SILENT
    assert source.profile == WITH_AUDIO

    address.return_value = None
    assert await source.async_probe() == UNKNOWN


def test_a_slow_camera_does_not_hold_the_others_for_long():
    """The address is asked under the lock of the recorder."""
    from custom_components.homekit_secure_video.source import camera_source

    assert camera_source.ADDRESS_TIMEOUT_SECONDS == 20
