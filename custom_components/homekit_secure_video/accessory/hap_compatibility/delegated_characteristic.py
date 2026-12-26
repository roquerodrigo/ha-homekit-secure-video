"""The characteristic of HAP-python 6, for HAP-python 5.2."""

from typing import TYPE_CHECKING

from pyhap.characteristic import Characteristic

from .delegate_context import HomeKitSecureVideoDelegateContext

if TYPE_CHECKING:
    from collections.abc import Coroutine
    from uuid import UUID

    from ...models import JsonValue
    from .characteristic_delegate import HomeKitSecureVideoCharacteristicDelegate


class HomeKitSecureVideoDelegatedCharacteristic(Characteristic):
    """A characteristic whose reads and writes a delegate answers."""

    def __init__(
        self,
        display_name: str,
        type_id: UUID,
        properties: dict[str, str | list[str] | dict[str, int]],
    ) -> None:
        """Initialize a characteristic that serves its value until it has a delegate."""
        super().__init__(display_name, type_id, properties)
        self.delegate: HomeKitSecureVideoCharacteristicDelegate | None = None

    def get_value(self) -> JsonValue:
        """Answer the read of a controller."""
        if self.delegate is not None:
            context = HomeKitSecureVideoDelegateContext(self, None)
            self.value = self.to_valid_value(_run(self.delegate.on_get(context)))
        return self.value

    def client_update_value(
        self, value: JsonValue, sender_client_addr: tuple[str, int] | None = None
    ) -> JsonValue:
        """Apply the write of a controller, or keep the value when it fails."""
        previous = self.value
        # HAP-python inspects the signature, whose annotations do not exist at
        # runtime: the lambda has none.
        self.setter_callback = lambda value: self._apply(value, sender_client_addr)
        try:
            return super().client_update_value(value, sender_client_addr)
        except Exception:
            self.value = previous
            raise

    def to_HAP(self, include_value: bool = True) -> dict[str, JsonValue]:  # noqa: FBT001, FBT002, N802 -- HAP-python's signature
        """Describe the characteristic with the value it has, without a read."""
        description: dict[str, JsonValue] = super().to_HAP(include_value=False)
        if not include_value or "pr" not in self.properties["Permissions"]:
            return description
        # HAP-python keeps the one it returned, to compare the accessory with.
        return {**description, "value": self.value}

    def _apply(
        self, value: JsonValue, sender_client_addr: tuple[str, int] | None
    ) -> JsonValue:
        """Hand the write, whose value is stored already, to the delegate."""
        if self.delegate is None:
            return None
        context = HomeKitSecureVideoDelegateContext(self, sender_client_addr)
        return _run(self.delegate.on_set(value, context))


def _run(answer: Coroutine[None, None, JsonValue]) -> JsonValue:
    """Run a delegate to its end: HAP-python 5.2 needs the answer at once."""
    try:
        answer.send(None)
    except StopIteration as finished:
        return finished.value
    answer.close()
    message = "A delegate has to answer without waiting"
    raise RuntimeError(message)
