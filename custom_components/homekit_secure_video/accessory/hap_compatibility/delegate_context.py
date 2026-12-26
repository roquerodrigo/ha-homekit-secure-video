"""The context of HAP-python 6, for HAP-python 5.2."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyhap.characteristic import Characteristic


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoDelegateContext:
    """
    What a delegate knows about the read or the write it answers.

    The fields the integration uses, out of the ones HAP-python 6 has. There the
    connection is a handle, here the address of the controller: either is only good
    for handing it back to the driver.
    """

    characteristic: Characteristic
    connection: tuple[str, int] | None
