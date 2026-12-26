"""The delegate of SelectedCameraRecordingConfiguration."""

from typing import TYPE_CHECKING

from pyhap.const import HAP_SERVER_STATUS

from ...recording.exceptions import HomeKitSecureVideoRecordingError
from ..hap_compatibility import CharacteristicDelegate, HapStatusError

if TYPE_CHECKING:
    from collections.abc import Callable

    from pyhap.context import CharReadContext, CharWriteContext


class HomeKitSecureVideoSelectedRecordingConfigurationDelegate(CharacteristicDelegate):
    """
    The delegate of SelectedCameraRecordingConfiguration.

    Reading it before HomeKit has negotiated a configuration has to fail:
    answering an empty value with a success status tells the controller a
    configuration is already in place, and it then never writes one.
    """

    def __init__(self, read: Callable[[], str], written: Callable[[str], None]) -> None:
        """Take the reader of the negotiated value, and who to tell about a write."""
        self._read = read
        self._written = written

    async def on_get(self, context: CharReadContext) -> str:  # noqa: ARG002 -- HAP-python's signature
        """
        Answer with the negotiated configuration, failing when there is none.

        HAP-python answers the read with this status whatever is raised; the type
        decides whether the log gets a traceback for a read that is expected to
        fail on a fresh accessory.
        """
        try:
            return self._read()
        except HomeKitSecureVideoRecordingError as exception:
            raise HapStatusError(
                HAP_SERVER_STATUS.SERVICE_COMMUNICATION_FAILURE
            ) from exception

    async def on_set(
        self,
        value: str,
        context: CharWriteContext,  # noqa: ARG002 -- HAP-python's signature
    ) -> None:
        """Take the configuration HomeKit chose."""
        self._written(value)
