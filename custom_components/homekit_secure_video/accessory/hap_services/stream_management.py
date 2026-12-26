"""The Active characteristic of the live view slots."""

from typing import TYPE_CHECKING, Final
from uuid import UUID

from pyhap.characteristic import Characteristic

if TYPE_CHECKING:
    from pyhap.camera import Camera

ACTIVE: Final = "Active"
ACTIVE_UUID: Final = UUID("000000B0-0000-1000-8000-0026BB765291")


def add_active_to_stream_managements(accessory: Camera) -> None:
    """
    Mark every live view slot as available, as HomeKit expects.

    HAP-python publishes this characteristic by itself and ignores a second one,
    but the ids handed out here stay taken. Every service added later is numbered
    after them, and a paired HomeKit knows it by that number: this cannot go away
    without breaking the recording and the automations of the paired cameras.
    """
    for service in accessory.services:
        if service.display_name != "CameraRTPStreamManagement":
            continue
        active = Characteristic(
            ACTIVE,
            ACTIVE_UUID,
            {
                "Format": "uint8",
                "Permissions": ["pr", "pw", "ev"],
                "ValidValues": {"Inactive": 0, "Active": 1},
            },
        )
        active.value = 1
        service.add_characteristic(active)
        active.broker = accessory
        accessory.iid_manager.assign(active)
