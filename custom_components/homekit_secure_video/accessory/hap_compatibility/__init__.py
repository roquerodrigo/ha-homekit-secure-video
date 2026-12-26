"""
What HAP-python 5.2 lacks of HAP-python 6, which the integration is written for.

Home Assistant pins 6 from 2027.1 on, and 5.2 before. Delete this package when
`hacs.json` asks for 2027.1, and import its three names from where the first branch
below does, in the integration and in the tests.
"""

from importlib.util import find_spec

if find_spec("pyhap.delegates") is not None:
    # Outside a try: a name that goes missing has to fail, not to fall back to 5.2.
    from pyhap.characteristic import Characteristic
    from pyhap.delegates import CharacteristicDelegate
    from pyhap.errors import HapStatusError
else:
    from pyhap.characteristic import CharacteristicError as HapStatusError

    from .characteristic_delegate import (
        HomeKitSecureVideoCharacteristicDelegate as CharacteristicDelegate,
    )
    from .delegated_characteristic import (
        HomeKitSecureVideoDelegatedCharacteristic as Characteristic,
    )

__all__ = ["Characteristic", "CharacteristicDelegate", "HapStatusError"]
