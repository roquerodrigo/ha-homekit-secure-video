import pytest

from custom_components.homekit_secure_video.accessory.hap_services import (
    HomeKitSecureVideoCameraOperatingModeService,
)

from ...builders import write


@pytest.fixture
def changes():
    return []


@pytest.fixture
def operating_mode(changes):
    return HomeKitSecureVideoCameraOperatingModeService(lambda: changes.append(True))


def test_everything_starts_switched_on(operating_mode):
    assert operating_mode.is_camera_active
    assert operating_mode.are_event_snapshots_active
    assert operating_mode.are_periodic_snapshots_active


def test_every_switch_tells_that_it_changed(operating_mode, changes):
    write(operating_mode.service, "HomeKitCameraActive", 0)
    write(operating_mode.service, "EventSnapshotsActive", 0)
    write(operating_mode.service, "PeriodicSnapshotsActive", 0)

    assert changes == [True, True, True]
    assert not operating_mode.is_camera_active
    assert not operating_mode.are_event_snapshots_active
    assert not operating_mode.are_periodic_snapshots_active


def test_restoring_tells_nobody(operating_mode, changes):
    operating_mode.restore(
        event_snapshots_active=False,
        homekit_camera_active=False,
        periodic_snapshots_active=True,
    )

    assert changes == []
    assert not operating_mode.are_event_snapshots_active
    assert not operating_mode.is_camera_active
    assert operating_mode.are_periodic_snapshots_active
