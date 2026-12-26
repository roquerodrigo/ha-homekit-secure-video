"""The delegate of HAP-python 6, for HAP-python 5.2."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...models import JsonValue
    from .delegate_context import HomeKitSecureVideoDelegateContext


class HomeKitSecureVideoCharacteristicDelegate:
    """Answers the reads and the writes of a characteristic."""

    async def on_get(self, context: HomeKitSecureVideoDelegateContext) -> JsonValue:
        """Answer a read with the value."""
        raise NotImplementedError

    async def on_set(
        self, value: JsonValue, context: HomeKitSecureVideoDelegateContext
    ) -> JsonValue:
        """Apply a write, and return its answer if it has one."""
