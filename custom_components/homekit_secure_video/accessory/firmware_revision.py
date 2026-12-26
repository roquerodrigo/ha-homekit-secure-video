"""The firmware revision the accessory reports."""

import re
from typing import Final

# HomeKit requires a firmware revision shaped like "x[.y[.z]]" and validates
# it: left empty, a controller keeps re-reading it and refuses to apply
# settings to the accessory.
_FIRMWARE_REVISION: Final = re.compile(r"\d+(\.\d+){0,2}")
DEFAULT_FIRMWARE_REVISION: Final = "1.0.0"


def firmware_revision(version: str) -> str:
    """Return the integration version, or a valid stand-in HomeKit accepts."""
    if _FIRMWARE_REVISION.fullmatch(version):
        return version
    return DEFAULT_FIRMWARE_REVISION
