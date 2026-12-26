from unittest.mock import MagicMock

import pytest
from pyhap.characteristic import CharacteristicError

from custom_components.homekit_secure_video.accessory.hap_services import (
    HomeKitSecureVideoRecordingManagementService,
)
from custom_components.homekit_secure_video.recording.configuration import (
    HomeKitSecureVideoEncodedOffer,
)

from ...builders import selected_tlv, write

OFFER = HomeKitSecureVideoEncodedOffer(camera="AQ==", video="Ag==", audio="Aw==")
SELECTED = "SelectedCameraRecordingConfiguration"


@pytest.fixture
def changes():
    return []


@pytest.fixture
def management(changes):
    return HomeKitSecureVideoRecordingManagementService(
        OFFER, lambda: changes.append(True)
    )


def _state(**overrides):
    return {
        "supported_configuration_fingerprint": OFFER.fingerprint,
        "selected_configuration": selected_tlv(),
        "recording_active": True,
        "recording_audio_active": False,
        "event_snapshots_active": True,
        "homekit_camera_active": True,
        "periodic_snapshots_active": False,
        **overrides,
    }


def test_the_offer_is_published(management):
    published = {
        characteristic.display_name: characteristic.value
        for characteristic in management.service.characteristics
    }

    assert published == {
        "Active": 0,
        "RecordingAudioActive": 1,
        "SupportedCameraRecordingConfiguration": "AQ==",
        "SupportedVideoRecordingConfiguration": "Ag==",
        "SupportedAudioRecordingConfiguration": "Aw==",
        SELECTED: "",
    }
    assert management.supported_configuration_fingerprint == OFFER.fingerprint


def test_recording_starts_disabled(management):
    assert not management.is_recording_enabled
    assert management.selected_configuration is None


def test_homekit_can_enable_recording(management, changes):
    write(management.service, SELECTED, selected_tlv())
    write(management.service, "Active", 1)
    write(management.service, "RecordingAudioActive", 0)

    assert management.is_recording_enabled
    assert not management.is_audio_enabled
    assert management.selected_configuration.width == 1920
    assert management.selected_configuration_value == selected_tlv()
    assert changes == [True, True, True]


@pytest.mark.parametrize("value", ["not-a-tlv", selected_tlv(audio_codec=9)])
def test_a_configuration_that_cannot_be_read_leaves_the_camera_working(
    management, changes, value
):
    """An error here is what the Home app reports as "unable to configure"."""
    write(management.service, SELECTED, value)

    assert management.selected_configuration is None
    assert changes == []
    with pytest.raises(CharacteristicError):
        management.service.get_characteristic(SELECTED).get_value()


def test_rewriting_the_same_configuration_announces_nothing(management, changes):
    """A hub that cannot record rewrites the configuration it already chose."""
    for _ in range(5):
        write(management.service, SELECTED, selected_tlv())

    assert changes == [True]

    write(management.service, SELECTED, selected_tlv(width=1280, height=720))

    assert changes == [True, True]
    assert management.selected_configuration.width == 1280


def test_reading_the_configuration_before_one_is_chosen_fails(management):
    """An empty value with a success status would keep HomeKit from choosing."""
    characteristic = management.service.get_characteristic(SELECTED)

    with pytest.raises(CharacteristicError):
        characteristic.get_value()

    write(management.service, SELECTED, selected_tlv())

    assert characteristic.get_value() == selected_tlv()


def test_the_accessory_description_never_fails(management):
    characteristic = management.service.get_characteristic(SELECTED)
    characteristic.broker = MagicMock()
    characteristic.broker.iid_manager.get_iid.return_value = 35

    assert characteristic.to_HAP()["value"] == ""
    # HAP-python compares the accessory with the description that has no values.
    assert "value" not in characteristic.to_HAP(include_value=False)

    write(management.service, SELECTED, selected_tlv())
    characteristic.broker.iid_manager.get_iid.return_value = 35

    assert characteristic.to_HAP()["value"] == selected_tlv()


def test_restore_takes_back_the_negotiation(management, changes):
    management.restore(_state())

    assert management.selected_configuration.width == 1920
    assert management.selected_configuration_value == selected_tlv()
    assert management.is_recording_enabled
    assert not management.is_audio_enabled
    assert management.service.get_characteristic(SELECTED).get_value() == selected_tlv()
    assert changes == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"supported_configuration_fingerprint": "stale"},
        {"selected_configuration": None},
        {"selected_configuration": selected_tlv(audio_codec=9)},
    ],
    ids=["another offer", "nothing selected", "unreadable"],
)
def test_restore_without_a_usable_selection_keeps_the_switches(management, overrides):
    management.restore(_state(**overrides))

    assert management.selected_configuration is None
    assert management.selected_configuration_value is None
    assert management.is_recording_enabled
