"""The delegate of a switch HomeKit writes, which serves what was written."""

from typing import TYPE_CHECKING

from ..hap_compatibility import CharacteristicDelegate

if TYPE_CHECKING:
    from collections.abc import Callable

    from pyhap.context import CharReadContext, CharWriteContext


class HomeKitSecureVideoStoredValueDelegate(CharacteristicDelegate):
    """The delegate of a switch HomeKit writes, which serves what was written."""

    def __init__(self, written: Callable[[int], None]) -> None:
        """Take who to tell about a write, once the value is stored."""
        self._written = written

    async def on_get(self, context: CharReadContext) -> int:
        """Answer with the stored value."""
        value: int = context.characteristic.value
        return value

    async def on_set(
        self,
        value: int,
        context: CharWriteContext,  # noqa: ARG002 -- HAP-python's signature
    ) -> None:
        """Follow the switch."""
        self._written(value)
