"""The doorbell presses HomeKit is told about."""

from typing import TYPE_CHECKING, Final

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_state_change_event

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import Event, EventStateChangedData, HomeAssistant
    from pyhap.service import Service

SINGLE_PRESS: Final = 0


class HomeKitSecureVideoDoorbellTrigger:
    """Reports a press to HomeKit each time a sensor turns on."""

    def __init__(self, hass: HomeAssistant, service: Service, entity_id: str) -> None:
        """Take the HomeKit service and the sensor."""
        self._hass = hass
        self._entity_id = entity_id
        self._press = service.get_characteristic("ProgrammableSwitchEvent")
        self._unsubscribe: Callable[[], None] | None = None

    def start(self) -> None:
        """Start reporting presses."""
        self._unsubscribe = async_track_state_change_event(
            self._hass, [self._entity_id], self._async_handle_event
        )

    def stop(self) -> None:
        """Stop following the sensor."""
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

    @callback
    def _async_handle_event(self, event: Event[EventStateChangedData]) -> None:
        """
        Report a press.

        An attribute update while on, or a sensor coming back from unavailable, is
        not a new press.
        """
        old_state = event.data["old_state"]
        new_state = event.data["new_state"]
        if (
            old_state is not None
            and old_state.state == STATE_OFF
            and new_state is not None
            and new_state.state == STATE_ON
        ):
            self._press.set_value(SINGLE_PRESS)
