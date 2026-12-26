"""An installation where only the network, the camera and ffmpeg are replaced."""

import asyncio
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.setup import async_setup_component
from pyhap.accessory_driver import AccessoryDriver
from pytest_homeassistant.common import MockConfigEntry
from zeroconf._services.registry import ServiceRegistry

from custom_components.homekit_secure_video.const import DOMAIN

ENTRY_ID = "01JD0000000000000000000000"
CAMERA = "camera.porch"
MOTION = "binary_sensor.porch_motion"
DOORBELL = "binary_sensor.porch_doorbell"
SOURCE = "rtsp://viewer:example@192.0.2.10:554/live"
FULL_HD = {
    "codec_type": "video",
    "codec_name": "h264",
    "profile": "High",
    "level": 41,
    "width": 1920,
    "height": 1080,
    "avg_frame_rate": "20/1",
}
SQUARE = FULL_HD | {"width": 1536, "height": 1536, "avg_frame_rate": "30/1"}
SOUND = {"codec_type": "audio", "codec_name": "aac", "sample_rate": "16000"}

SCENARIOS = {
    "motion_and_doorbell": (
        {"motion_entity_id": MOTION, "doorbell_entity_id": DOORBELL},
        {},
        [FULL_HD, SOUND],
    ),
    "motion_only": ({"motion_entity_id": MOTION}, {}, [FULL_HD]),
    "no_trigger": ({}, {}, [FULL_HD]),
    "always_on_square_capped": (
        {"always_on_motion": True},
        {
            "max_width": 1080,
            "max_height": 1080,
            "max_fps": 15,
            "reencode": False,
            "stream_audio": False,
        },
        [SQUARE, SOUND],
    ),
    "camera_that_does_not_answer": ({"motion_entity_id": MOTION}, {}, []),
}

LOOPBACK = {
    "name": "lo",
    "index": 1,
    "auto": True,
    "default": True,
    "enabled": True,
    "ipv4": [{"address": "127.0.0.1", "network_prefix": 8}],
    "ipv6": [],
}


async def eventually(condition, timeout_seconds=5):
    """Wait for what a task, a connection or a process does on its own."""
    async with asyncio.timeout(timeout_seconds):
        while not condition():
            await asyncio.sleep(0.01)


class Installation:
    """
    Home Assistant with one camera, and what the outside world sees of it.

    ``drivers`` are the ones of HAP-python that were given an accessory,
    ``stream_source`` answers for the camera, and ``zeroconf`` got the
    announcements that would go to the network; ``announcing`` is cleared to hold them.
    """

    def __init__(self, hass, ffmpeg, zeroconf, port):
        self.hass = hass
        self.ffmpeg = ffmpeg
        self.zeroconf = zeroconf
        self.port = port
        self.drivers = []
        self.stream_source = AsyncMock(return_value=SOURCE)
        self.entry = None
        # The registry of zeroconf itself, which refuses the same name twice.
        self._registry = ServiceRegistry()
        self.announcing = asyncio.Event()
        self.announcing.set()
        zeroconf.async_register_service.side_effect = self._register
        zeroconf.async_update_service.side_effect = self._update
        zeroconf.async_unregister_service.side_effect = self._unregister

    @property
    def driver(self):
        return self.drivers[-1]

    @property
    def listening(self):
        """The drivers whose server accepts connections."""
        return [
            driver
            for driver in self.drivers
            if driver.http_server.server and driver.http_server.server.is_serving()
        ]

    @property
    def announced(self):
        """How many of the announcements were not withdrawn."""
        return len(self._registry.async_get_service_infos())

    async def publish(self, scenario="motion_and_doorbell", *, version=3):
        linked, options, streams = SCENARIOS[scenario]
        if streams:
            self.ffmpeg.sends(streams)
        self.entry = MockConfigEntry(
            domain=DOMAIN,
            entry_id=ENTRY_ID,
            title="Porch",
            unique_id=CAMERA,
            version=version,
            data={
                "camera_entity_id": CAMERA,
                "port": self.port,
                "pairing_code": "123-45-678",
                "setup_id": "1AB2",
                **linked,
            },
            options=options,
        )
        self.entry.add_to_hass(self.hass)
        assert await self.hass.config_entries.async_setup(ENTRY_ID)
        assert self.entry.state is ConfigEntryState.LOADED
        return self.entry

    async def unload(self):
        if self.entry and self.entry.state is ConfigEntryState.LOADED:
            await self.hass.config_entries.async_unload(ENTRY_ID)

    async def prepare(self):
        await async_setup_component(
            self.hass, "ffmpeg", {"ffmpeg": {"ffmpeg_bin": str(self.ffmpeg.path)}}
        )
        self.hass.states.async_set(MOTION, "off")
        self.hass.states.async_set(DOORBELL, "off")

    def replaced(self):
        """Return the patches of everything that would leave the machine."""
        add_accessory = AccessoryDriver.add_accessory

        def collect(driver, accessory):
            self.drivers.append(driver)
            add_accessory(driver, accessory)

        return (
            patch.object(AccessoryDriver, "add_accessory", collect),
            patch(
                "homeassistant.components.network.util.async_get_source_ip",
                return_value="127.0.0.1",
            ),
            patch(
                "homeassistant.components.network.async_get_adapters",
                AsyncMock(return_value=[LOOPBACK]),
            ),
            patch(
                "homeassistant.components.camera.async_get_stream_source",
                self.stream_source,
            ),
        )

    async def _register(self, info, **_options):
        self._registry.async_add(info)
        # Like zeroconf, whose packets go out after the call.
        return asyncio.get_running_loop().create_task(self.announcing.wait())

    async def _update(self, info):
        self._registry.async_update(info)
        return _done()

    async def _unregister(self, info):
        self._registry.async_remove(info)
        return _done()


def _done():
    """Answer like zeroconf once the packets are out, awaited or not."""
    sent = asyncio.get_running_loop().create_future()
    sent.set_result(None)
    return sent
