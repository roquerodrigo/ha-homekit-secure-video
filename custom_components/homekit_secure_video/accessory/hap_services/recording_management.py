"""The CameraRecordingManagement service, where HomeKit negotiates recordings."""

from typing import TYPE_CHECKING, Final
from uuid import UUID

from pyhap.service import Service

from ...const import LOGGER
from ...recording.configuration import parse_selected_configuration
from ...recording.exceptions import HomeKitSecureVideoRecordingError
from ..hap_compatibility import Characteristic
from .selected_recording_configuration_delegate import (
    HomeKitSecureVideoSelectedRecordingConfigurationDelegate,
)
from .stored_value_delegate import HomeKitSecureVideoStoredValueDelegate

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...models import HomeKitSecureVideoRecordingState
    from ...recording.configuration import (
        HomeKitSecureVideoEncodedOffer,
        HomeKitSecureVideoSelectedConfiguration,
    )

SERVICE_UUID: Final = UUID("00000204-0000-1000-8000-0026BB765291")
ACTIVE_UUID: Final = UUID("000000B0-0000-1000-8000-0026BB765291")
SUPPORTED_CAMERA_UUID: Final = UUID("00000205-0000-1000-8000-0026BB765291")
SUPPORTED_VIDEO_UUID: Final = UUID("00000206-0000-1000-8000-0026BB765291")
SUPPORTED_AUDIO_UUID: Final = UUID("00000207-0000-1000-8000-0026BB765291")
SELECTED_CONFIGURATION_UUID: Final = UUID("00000209-0000-1000-8000-0026BB765291")
RECORDING_AUDIO_ACTIVE_UUID: Final = UUID("00000226-0000-1000-8000-0026BB765291")

ACTIVE = "Active"
SELECTED_CAMERA_RECORDING_CONFIGURATION = "SelectedCameraRecordingConfiguration"
RECORDING_AUDIO_ACTIVE = "RecordingAudioActive"


class HomeKitSecureVideoRecordingManagementService:
    """
    The CameraRecordingManagement service, where HomeKit negotiates recordings.

    HomeKit picks one recording configuration here and switches recording on.
    """

    def __init__(
        self,
        offer: HomeKitSecureVideoEncodedOffer,
        changed: Callable[[], None],
    ) -> None:
        """Publish an offer, and take who to tell when HomeKit writes something."""
        self._offer = offer
        self._changed = changed
        self._selected: HomeKitSecureVideoSelectedConfiguration | None = None
        self._selected_value: str | None = None
        self.service = self._build_service()

    @property
    def is_recording_enabled(self) -> bool:
        """Return whether HomeKit switched recording on."""
        return bool(self.service.get_characteristic(ACTIVE).value)

    @property
    def is_audio_enabled(self) -> bool:
        """Return whether HomeKit wants audio in the recordings."""
        return bool(self.service.get_characteristic(RECORDING_AUDIO_ACTIVE).value)

    @property
    def selected_configuration(self) -> HomeKitSecureVideoSelectedConfiguration | None:
        """Return the configuration HomeKit negotiated, if any."""
        return self._selected

    @property
    def selected_configuration_value(self) -> str | None:
        """Return the negotiated configuration as HomeKit wrote it, if any."""
        return self._selected_value

    @property
    def supported_configuration_fingerprint(self) -> str:
        """Return the digest of the offer the negotiation was made against."""
        return self._offer.fingerprint

    def restore(self, state: HomeKitSecureVideoRecordingState) -> None:
        """
        Take back what HomeKit had negotiated before the accessory restarted.

        A hub remembers the negotiation and does not repeat it on every
        connection: one that finds recording switched on and the configuration
        gone reads the failure, subscribes, and never writes again. The
        configuration is only taken back while the offer it was selected from
        still stands.
        """
        selected = state["selected_configuration"]
        if selected is not None:
            if state["supported_configuration_fingerprint"] == self._offer.fingerprint:
                if self._select(selected):
                    LOGGER.debug(
                        "Restored the recording configuration %s", self._selected
                    )
            else:
                LOGGER.debug(
                    "Discarding the recording configuration HomeKit selected: "
                    "the offer has changed since"
                )
        self.service.get_characteristic(ACTIVE).value = int(state["recording_active"])
        self.service.get_characteristic(RECORDING_AUDIO_ACTIVE).value = int(
            state["recording_audio_active"]
        )

    def _build_service(self) -> Service:
        """Build the service with the characteristics HomeKit reads and writes."""
        service = Service(SERVICE_UUID, "CameraRecordingManagement")

        active = Characteristic(
            ACTIVE,
            ACTIVE_UUID,
            {
                "Format": "uint8",
                "Permissions": ["pr", "pw", "ev"],
                "ValidValues": {"Inactive": 0, "Active": 1},
            },
        )
        active.value = 0
        active.delegate = HomeKitSecureVideoStoredValueDelegate(
            self._handle_active_write
        )
        service.add_characteristic(active)

        audio_active = Characteristic(
            RECORDING_AUDIO_ACTIVE,
            RECORDING_AUDIO_ACTIVE_UUID,
            {
                "Format": "uint8",
                "Permissions": ["pr", "pw", "ev"],
                "ValidValues": {"Disable": 0, "Enable": 1},
            },
        )
        audio_active.value = 1
        audio_active.delegate = HomeKitSecureVideoStoredValueDelegate(
            self._handle_audio_active_write
        )
        service.add_characteristic(audio_active)

        for display_name, type_id, value in (
            (
                "SupportedCameraRecordingConfiguration",
                SUPPORTED_CAMERA_UUID,
                self._offer.camera,
            ),
            (
                "SupportedVideoRecordingConfiguration",
                SUPPORTED_VIDEO_UUID,
                self._offer.video,
            ),
            (
                "SupportedAudioRecordingConfiguration",
                SUPPORTED_AUDIO_UUID,
                self._offer.audio,
            ),
        ):
            characteristic = Characteristic(
                display_name, type_id, {"Format": "tlv8", "Permissions": ["pr", "ev"]}
            )
            characteristic.value = value
            service.add_characteristic(characteristic)

        selected = Characteristic(
            SELECTED_CAMERA_RECORDING_CONFIGURATION,
            SELECTED_CONFIGURATION_UUID,
            {"Format": "tlv8", "Permissions": ["pr", "pw", "ev"]},
        )
        selected.value = ""
        selected.delegate = HomeKitSecureVideoSelectedRecordingConfigurationDelegate(
            self._read_selected_configuration,
            self._handle_selected_configuration_write,
        )
        service.add_characteristic(selected)

        return service

    def _read_selected_configuration(self) -> str:
        """
        Return the negotiated configuration, failing when there is none.

        Answering an empty value with a success status tells the controller a
        configuration is already in place — an empty one — so it never writes
        the one it was about to negotiate. Failing the read is what the
        reference implementation does, and what makes the controller select.
        """
        if self._selected_value is None:
            message = "No recording configuration has been selected yet"
            raise HomeKitSecureVideoRecordingError(message)
        return self._selected_value

    def _handle_active_write(self, value: int) -> None:
        """React to HomeKit switching recording on or off."""
        LOGGER.debug("HomeKit set recording active to %s", value)
        self._changed()

    def _handle_audio_active_write(self, value: int) -> None:
        """Follow HomeKit turning the audio of recordings on or off."""
        LOGGER.debug("HomeKit set the recording audio to %s", value)
        self._changed()

    def _handle_selected_configuration_write(self, value: str) -> None:
        """
        Store the configuration HomeKit negotiated.

        Anything raised here reaches the controller as a failed write, and the
        Home app turns that into "unable to configure this camera" — so a
        configuration this integration cannot read is logged and dropped
        instead, leaving recording off rather than the whole camera broken.
        """
        # A hub that cannot record rewrites the configuration it already
        # negotiated hundreds of times a minute. Re-announcing a change that
        # did not happen republishes every entity of the entry behind it, so
        # an identical write is the same as no write at all.
        if value == self._selected_value:
            return

        LOGGER.debug("HomeKit wrote the recording configuration %s", value)
        if not self._select(value):
            return
        LOGGER.debug("HomeKit selected the recording configuration %s", self._selected)
        self._changed()

    def _select(self, value: str) -> bool:
        """Take a configuration into use, or say why it cannot be."""
        try:
            selected = parse_selected_configuration(value)
        except HomeKitSecureVideoRecordingError:
            LOGGER.exception("Failed to read the selected recording configuration")
            return False

        self._selected = selected
        self._selected_value = value
        self.service.get_characteristic(
            SELECTED_CAMERA_RECORDING_CONFIGURATION
        ).value = value
        return True
