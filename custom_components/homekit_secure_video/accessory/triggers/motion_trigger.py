"""The motion HomeKit starts a recording on."""

from typing import TYPE_CHECKING

from homeassistant.const import STATE_ON
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_state_change_event

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import Event, EventStateChangedData, HomeAssistant
    from pyhap.service import Service


class HomeKitSecureVideoMotionTrigger:
    """
    Mirrors a motion sensor onto the HomeKit one, or reports motion for good.

    Motion that never clears makes HomeKit open back-to-back recordings, which is
    how the camera ends up recording continuously.
    """

    def __init__(
        self, hass: HomeAssistant, service: Service, entity_id: str | None
    ) -> None:
        """Take the HomeKit service and the sensor, or None to report motion always."""
        self._hass = hass
        self._entity_id = entity_id
        self._detected = service.get_characteristic("MotionDetected")
        self._active = service.get_characteristic("StatusActive")
        self._unsubscribe: Callable[[], None] | None = None
        self.service = service

    def set_active(self, *, active: bool) -> None:
        """
        Tell HomeKit whether the trigger it records on is live.

        This mirrors HomeKitCameraActive, in both directions: left inactive after
        the camera is back, HomeKit refuses to switch the camera on.
        """
        self._active.set_value(active)

    def start(self) -> None:
        """Start reporting motion."""
        if self._entity_id is None:
            self._detected.set_value(value=True)
            return
        self._unsubscribe = async_track_state_change_event(
            self._hass, [self._entity_id], self._async_handle_event
        )
        self._detected.set_value(self._hass.states.is_state(self._entity_id, STATE_ON))

    def stop(self) -> None:
        """Stop following the sensor."""
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

    @callback
    def _async_handle_event(self, event: Event[EventStateChangedData]) -> None:
        """
        Report what the sensor says.

        The hub ends the clip itself a few seconds after it sees the motion end;
        an end of stream sent from here is never acknowledged.
        """
        new_state = event.data["new_state"]
        if new_state is not None:
            self._detected.set_value(new_state.state == STATE_ON)
