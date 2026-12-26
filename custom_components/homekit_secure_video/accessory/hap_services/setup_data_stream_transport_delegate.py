"""The delegate of SetupDataStreamTransport, which answers per HAP session."""

from typing import TYPE_CHECKING

from ..hap_compatibility import CharacteristicDelegate

if TYPE_CHECKING:
    from collections.abc import Callable

    from pyhap.connection import HAPConnectionHandle
    from pyhap.context import CharReadContext, CharWriteContext


class HomeKitSecureVideoSetupDataStreamTransportDelegate(CharacteristicDelegate):
    """
    The delegate of SetupDataStreamTransport, which answers per HAP session.

    The write carries the controller's half of the data stream key salt, and
    the answer has to be derived from the secret of the very HAP session that
    wrote it — so this one hands on who wrote.
    """

    def __init__(
        self, set_up: Callable[[str, HAPConnectionHandle], tuple[str, str]]
    ) -> None:
        """Take what prepares a session and returns the answer and the value."""
        self._set_up = set_up

    async def on_get(self, context: CharReadContext) -> str:
        """
        Answer with the last session that was set up, without its key salt.

        HAP-python 6 only asks this for the controllers that did not write: the one
        that did reads the answer to its write again, salt included.
        """
        value: str = context.characteristic.value
        return value

    async def on_set(self, value: str, context: CharWriteContext) -> str:
        """
        Answer a setup write with the session parameters of that controller.

        The value left behind for the other controllers omits the accessory key
        salt — the characteristic is readable, and the salt belongs only to the
        answer to the write that produced it.
        """
        answer, readable_value = self._set_up(value, context.connection)
        context.characteristic.value = readable_value
        return answer
