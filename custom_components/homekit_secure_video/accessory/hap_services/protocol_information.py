"""The ProtocolInformation service every HAP accessory has to publish."""

from typing import Final
from uuid import UUID

from pyhap.characteristic import Characteristic
from pyhap.service import Service

HAP_PROTOCOL_VERSION: Final = "1.1.0"
SERVICE_UUID: Final = UUID("000000A2-0000-1000-8000-0026BB765291")
VERSION_UUID: Final = UUID("00000037-0000-1000-8000-0026BB765291")


def build_protocol_information_service() -> Service:
    """
    Build the service HAP-python leaves out of a camera.

    It adds its own only to an accessory created with an id already, which a
    standalone one gets later, and controllers treat an accessory without the
    service as incomplete.
    """
    service = Service(SERVICE_UUID, "ProtocolInformation")
    version = Characteristic(
        "Version", VERSION_UUID, {"Format": "string", "Permissions": ["pr"]}
    )
    version.value = HAP_PROTOCOL_VERSION
    service.add_characteristic(version)
    return service
