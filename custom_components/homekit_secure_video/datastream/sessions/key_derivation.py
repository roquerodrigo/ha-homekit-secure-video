"""Derivation of the keys of a session from the HAP session that opens it."""

import os
from typing import TYPE_CHECKING

from ..constants import (
    ACCESSORY_TO_CONTROLLER_INFO,
    CONTROLLER_TO_ACCESSORY_INFO,
    KEY_SALT_LENGTH,
)
from .session_keys import HomeKitSecureVideoDataStreamSessionKeys

if TYPE_CHECKING:
    from collections.abc import Callable


def derive_session_keys(
    derive_key: Callable[[bytes, bytes], bytes | None], controller_key_salt: bytes
) -> HomeKitSecureVideoDataStreamSessionKeys | None:
    """
    Derive both directions, or None when the HAP session is gone.

    ``derive_key`` turns a salt and an info string into a key of the HAP session.
    The salt is the controller's random half followed by ours, and the two keys
    differ only by the info string: the controller does the same on its side, so
    both ends land on the same keys.
    """
    accessory_key_salt = os.urandom(KEY_SALT_LENGTH)
    salt = controller_key_salt + accessory_key_salt
    accessory_to_controller = derive_key(salt, ACCESSORY_TO_CONTROLLER_INFO)
    controller_to_accessory = derive_key(salt, CONTROLLER_TO_ACCESSORY_INFO)
    if accessory_to_controller is None or controller_to_accessory is None:
        return None
    return HomeKitSecureVideoDataStreamSessionKeys(
        accessory_to_controller=accessory_to_controller,
        controller_to_accessory=controller_to_accessory,
        accessory_key_salt=accessory_key_salt,
    )
