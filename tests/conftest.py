import contextlib
import shutil
from importlib.metadata import version
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.camera import CameraEntityFeature
from homeassistant.const import ATTR_SUPPORTED_FEATURES
from pytest_homeassistant.common import MockConfigEntry

from custom_components.homekit_secure_video.const import DOMAIN
from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)

from .fake_ffmpeg import FakeFfmpeg
from .hap_connection import PAIRING_FILE, HapConnection
from .installation import ENTRY_ID, Installation

if TYPE_CHECKING:
    from collections.abc import Generator

CAMERA_ENTITY_ID = "camera.front_door"
MOTION_ENTITY_ID = "binary_sensor.front_door_motion"
DOORBELL_ENTITY_ID = "binary_sensor.front_door_doorbell"
PAIRING_CODE = "123-45-678"
SETUP_URI = "X-HM://00PYAAAAAB1AB"
SETUP_ID = "1AB2"
CAMERA_MODE = "stream"
SOURCE_PROFILE = HomeKitSecureVideoSourceProfile(
    video_codec="h264",
    video_profile="High",
    video_level=40,
    width=1920,
    height=1080,
    frame_rate=30.0,
    audio_codec=None,
    audio_sample_rate=None,
)
HAP_PORT = 21064
DATA_STREAM_PORT = 45678

RECORDING_DIAGNOSTICS = {
    "enabled": True,
    "audio_enabled": False,
    "in_flight": False,
    "recordings_started": 2,
    "selected_configuration": {"width": 1920, "height": 1080},
    "last_session": {"fragments_sent": 7, "bytes_sent": 1024},
    "recorder": {
        "running": True,
        "has_initialization_segment": True,
        "prebuffer_capacity": 3,
        "prebuffered_fragments": 2,
        "prebuffered_bytes": 512,
    },
}


def pytest_report_header():
    """Say which HAP-python the suite runs on: it has to pass on two of them."""
    return f"HAP-python: {version('HAP-python')}"


@pytest.fixture(autouse=True)
def fail_on_deprecated_usage(caplog) -> Generator:
    yield
    assert not [
        record.getMessage()
        for phase in ("setup", "call")
        for record in caplog.get_records(phase)
        if record.name == "homeassistant.helpers.frame"
    ]


@pytest.fixture(autouse=True)
def auto_mock_zeroconf(mock_async_zeroconf):
    return mock_async_zeroconf


@pytest.fixture
def camera_state(hass):
    hass.states.async_set(
        CAMERA_ENTITY_ID,
        "idle",
        {
            "friendly_name": "Front Door",
            ATTR_SUPPORTED_FEATURES: CameraEntityFeature.STREAM,
        },
    )
    return CAMERA_ENTITY_ID


@pytest.fixture
def mock_accessory_driver() -> Generator:
    with patch(
        "custom_components.homekit_secure_video.accessory.manager"
        ".HomeKitSecureVideoAccessoryDriver"
    ) as driver_class:
        driver = driver_class.return_value
        driver.state = MagicMock(pincode=PAIRING_CODE.encode(), paired=False)
        driver.async_start = AsyncMock(return_value=None)
        driver.async_stop = AsyncMock(return_value=None)
        driver.add_accessory = MagicMock(return_value=None)
        yield driver


@pytest.fixture
def mock_camera_accessory() -> Generator:
    with patch(
        "custom_components.homekit_secure_video.accessory.manager"
        ".HomeKitSecureVideoCameraAccessory"
    ) as accessory_class:
        accessory = accessory_class.return_value
        accessory.xhm_uri = MagicMock(return_value=SETUP_URI)
        accessory.is_streaming = False
        accessory.services = []
        accessory.stop = AsyncMock()
        accessory.recording = MagicMock(
            is_in_flight=False,
            is_recorder_unhealthy=False,
            last_recording=None,
            camera_mode=CAMERA_MODE,
            diagnostics=RECORDING_DIAGNOSTICS,
        )
        yield accessory


@pytest.fixture
def mock_data_stream_server() -> Generator:
    with patch(
        "custom_components.homekit_secure_video.accessory.manager"
        ".HomeKitSecureVideoDataStreamServer"
    ) as server_class:
        server = server_class.return_value
        server.async_start = AsyncMock(return_value=None)
        server.async_stop = AsyncMock(return_value=None)
        server.port = DATA_STREAM_PORT
        yield server


@pytest.fixture
def mock_source_probe() -> Generator:
    with (
        patch(
            "custom_components.homekit_secure_video.source.camera_source"
            ".async_probe_source",
            AsyncMock(return_value=SOURCE_PROFILE),
        ) as probe,
        patch(
            "homeassistant.components.camera.async_get_stream_source",
            AsyncMock(return_value="rtsp://camera/stream"),
        ),
    ):
        yield probe


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir):
    """Give every test a folder of its own, with the one HAP-python writes to."""
    (Path(hass_tmp_config_dir) / ".storage").mkdir(exist_ok=True)
    return hass_tmp_config_dir


@pytest.fixture
async def installation(
    hass,
    hass_storage,
    tmp_path,
    socket_enabled,
    mock_async_zeroconf,
    unused_tcp_port,
):
    """Replace only what would leave the machine: the rest is real."""
    installation = Installation(
        hass, FakeFfmpeg(tmp_path), mock_async_zeroconf, unused_tcp_port
    )
    await installation.prepare()
    with contextlib.ExitStack() as patches:
        for replaced in installation.replaced():
            patches.enter_context(replaced)
        yield installation
        await installation.unload()


@pytest.fixture
def paired(hass_config_dir):
    """Store the pairing of a controller where HAP-python looks for it."""
    state = Path(hass_config_dir, ".storage", f"homekit_secure_video.{ENTRY_ID}.state")
    shutil.copy(PAIRING_FILE, state)
    return state


@pytest.fixture
async def connect(hass, installation, paired):
    """Publish the camera and connect to it with the keys of its pairing."""
    connections = []

    async def open_connection(scenario="motion_and_doorbell"):
        if installation.entry is None:
            await installation.publish(scenario)
        connection = await HapConnection.open(installation.port)
        connections.append(connection)
        return connection

    yield open_connection
    for connection in connections:
        await connection.close()


@pytest.fixture
def config_entry(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Front Door",
        version=3,
        data={
            "camera_entity_id": CAMERA_ENTITY_ID,
            "motion_entity_id": MOTION_ENTITY_ID,
            "doorbell_entity_id": DOORBELL_ENTITY_ID,
            "port": HAP_PORT,
            "pairing_code": PAIRING_CODE,
            "setup_id": SETUP_ID,
        },
        unique_id=CAMERA_ENTITY_ID,
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def config_entry_without_doorbell(hass):
    """Return an entry with no doorbell sensor linked."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Front Door",
        version=3,
        data={
            "camera_entity_id": CAMERA_ENTITY_ID,
            "motion_entity_id": MOTION_ENTITY_ID,
            "port": HAP_PORT,
            "pairing_code": PAIRING_CODE,
            "setup_id": SETUP_ID,
        },
        unique_id=CAMERA_ENTITY_ID,
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def setup_integration(
    hass,
    config_entry,
    camera_state,
    mock_accessory_driver,
    mock_camera_accessory,
    mock_data_stream_server,
    mock_source_probe,
):
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


@pytest.fixture
def setup_integration_factory(
    hass,
    config_entry,
    camera_state,
    mock_accessory_driver,
    mock_camera_accessory,
    mock_data_stream_server,
    mock_source_probe,
):
    """Set the entry up on demand, after a test has prepared the storage."""

    async def factory():
        await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()
        return mock_camera_accessory

    return factory


@pytest.fixture
def free_ports():
    with patch(
        "custom_components.homekit_secure_video.flows.port_reservation._is_port_free",
        return_value=True,
    ) as is_port_free:
        yield is_port_free
