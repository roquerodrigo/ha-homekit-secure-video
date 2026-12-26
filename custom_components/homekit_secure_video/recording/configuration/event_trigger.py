"""Events a recording can be triggered by."""

from enum import IntEnum


class HomeKitSecureVideoEventTrigger(IntEnum):
    """Events a recording can be triggered by."""

    MOTION = 0x01
    DOORBELL = 0x02
