from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.homekit_secure_video.accessory.camera_recording import (
    HomeKitSecureVideoCameraRecording,
)
from custom_components.homekit_secure_video.datastream import (
    HomeKitSecureVideoDataStreamServer,
)
from custom_components.homekit_secure_video.offer import build_recording_offer
from custom_components.homekit_secure_video.offer.offer_limits import (
    HomeKitSecureVideoOfferLimits,
)
from custom_components.homekit_secure_video.recording.encoding import (
    HomeKitSecureVideoRecordingDemand,
)
from custom_components.homekit_secure_video.storage import encode_source_profile

from ..builders import create_task, selected_tlv, write
from ..conftest import SOURCE_PROFILE

MODULE = "custom_components.homekit_secure_video.accessory.camera_recording"


@pytest.fixture
def changed():
    return MagicMock()


@pytest.fixture
def supervisor():
    with patch(f"{MODULE}.HomeKitSecureVideoRecorderSupervisor") as supervisor_class:
        supervisor_class.return_value.async_stop = AsyncMock()
        yield supervisor_class


@pytest.fixture
def recording(supervisor, changed):
    return HomeKitSecureVideoCameraRecording(
        MagicMock(profile=SOURCE_PROFILE, ffmpeg_binary="ffmpeg"),
        build_recording_offer(
            SOURCE_PROFILE, HomeKitSecureVideoOfferLimits(1920, 1080, 30)
        ),
        HomeKitSecureVideoDataStreamServer(),
        reencode=True,
        create_task=create_task,
        changed=changed,
        health_changed=lambda: None,
    )


def _enable(recording):
    write(
        recording.management.service,
        "SelectedCameraRecordingConfiguration",
        selected_tlv(),
    )
    write(recording.management.service, "Active", 1)


def test_the_mode_follows_what_homekit_selected(recording):
    operating_mode = recording.operating_mode.service
    assert recording.camera_mode == "detect_activity"

    write(operating_mode, "EventSnapshotsActive", 0)
    assert recording.camera_mode == "stream"

    _enable(recording)
    assert recording.camera_mode == "stream_and_record"

    write(operating_mode, "HomeKitCameraActive", 0)
    assert recording.camera_mode == "off"


def test_the_recorder_is_wanted_only_while_everything_is_set(recording, supervisor):
    demand = supervisor.call_args.args[2]
    assert demand() is None

    write(recording.management.service, "Active", 1)
    assert demand() is None

    _enable(recording)
    assert demand() == HomeKitSecureVideoRecordingDemand(
        recording.management.selected_configuration, with_audio=True
    )

    write(recording.operating_mode.service, "HomeKitCameraActive", 0)
    assert demand() is None


@pytest.mark.parametrize(
    ("service", "characteristic"),
    [("management", "Active"), ("operating_mode", "HomeKitCameraActive")],
)
def test_switching_off_closes_the_recording_in_flight(
    recording, supervisor, changed, service, characteristic
):
    _enable(recording)
    recording._deliveries = deliveries = MagicMock()

    write(getattr(recording, service).service, characteristic, 0)

    deliveries.abort.assert_called_once()
    assert supervisor.return_value.request_sync.call_count == changed.call_count == 3


def test_the_state_is_what_homekit_wrote(recording):
    write(recording.operating_mode.service, "HomeKitCameraActive", 0)
    write(recording.management.service, "RecordingAudioActive", 0)
    _enable(recording)

    assert recording.state == {
        "supported_configuration_fingerprint": (
            recording.management.supported_configuration_fingerprint
        ),
        "selected_configuration": selected_tlv(),
        "recording_active": True,
        "recording_audio_active": False,
        "event_snapshots_active": True,
        "homekit_camera_active": False,
        "periodic_snapshots_active": True,
        "source_profile": encode_source_profile(SOURCE_PROFILE),
    }


def test_restoring_starts_the_recorder_and_reports_nothing(
    recording, supervisor, changed
):
    _enable(recording)
    state = recording.state
    changed.reset_mock()
    supervisor.reset_mock()

    recording.restore(state)

    supervisor.return_value.request_sync.assert_called_once()
    changed.assert_not_called()
    assert recording.state == state


def test_the_diagnostics_describe_the_negotiation(recording):
    assert recording.diagnostics == {
        "enabled": False,
        "audio_enabled": True,
        "in_flight": False,
        "recordings_started": 0,
        "selected_configuration": None,
        "last_session": None,
        "recorder": {
            "running": False,
            "has_initialization_segment": False,
            "prebuffer_capacity": 0,
            "prebuffered_fragments": 0,
            "prebuffered_bytes": 0,
        },
    }

    _enable(recording)

    negotiated = recording.diagnostics["selected_configuration"]
    assert negotiated["width"] == 1920
    assert negotiated["audio_codec"] == "AAC_LC"
    assert negotiated["audio_sample_rate"] == "KHZ_16"


async def test_the_delivery_ends_before_the_recorder(recording, supervisor):
    order = []
    recording._deliveries = MagicMock()
    recording._deliveries.async_stop = AsyncMock(
        side_effect=lambda: order.append("delivery")
    )
    supervisor.return_value.async_stop.side_effect = lambda: order.append("recorder")

    await recording.async_stop()

    assert order == ["delivery", "recorder"]


async def test_a_listener_that_fails_does_not_reach_the_controller_nor_the_hub(
    recording, changed, caplog
):
    changed.side_effect = RuntimeError("listener is broken")

    write(recording.operating_mode.service, "EventSnapshotsActive", 0)
    _enable(recording)
    recording._deliveries._handle_session_closed()

    assert changed.call_count == 4
    assert caplog.text.count("Failed to report a change of the camera") == 4
    assert recording.management.is_recording_enabled
