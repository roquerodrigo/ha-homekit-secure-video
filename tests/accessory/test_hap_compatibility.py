"""Which HAP-python the integration takes its names from."""

import asyncio
import sys
from importlib.metadata import version
from importlib.util import find_spec, module_from_spec, spec_from_loader
from uuid import UUID

import pytest
from pyhap import characteristic as pyhap_characteristic

from custom_components.homekit_secure_video.accessory import hap_compatibility

IS_HAP_PYTHON_5 = version("HAP-python").startswith("5.")


class _WaitingDelegate(hap_compatibility.CharacteristicDelegate):
    async def on_set(self, _value, _context):
        await asyncio.sleep(0)


@pytest.mark.skipif(IS_HAP_PYTHON_5, reason="5.2 has none of the names")
def test_hap_python_6_brings_its_own_names():
    from pyhap import delegates, errors

    assert hap_compatibility.Characteristic is pyhap_characteristic.Characteristic
    assert hap_compatibility.CharacteristicDelegate is delegates.CharacteristicDelegate
    assert hap_compatibility.HapStatusError is errors.HapStatusError


@pytest.mark.skipif(not IS_HAP_PYTHON_5, reason="6 brings the names")
def test_hap_python_5_gets_the_names_of_the_package():
    own = (hap_compatibility.Characteristic, hap_compatibility.CharacteristicDelegate)
    assert all(name.__module__.startswith(hap_compatibility.__name__) for name in own)
    assert hap_compatibility.HapStatusError is pyhap_characteristic.CharacteristicError


def test_a_name_that_goes_missing_is_not_taken_for_the_version_before(monkeypatch):
    spec = spec_from_loader("pyhap.delegates", loader=None)
    monkeypatch.setitem(sys.modules, "pyhap.delegates", module_from_spec(spec))
    package = find_spec(hap_compatibility.__name__)

    with pytest.raises(ImportError, match="CharacteristicDelegate"):
        package.loader.exec_module(module_from_spec(package))


@pytest.mark.skipif(not IS_HAP_PYTHON_5, reason="6 waits for a delegate")
def test_a_delegate_that_waits_fails_the_write_and_keeps_the_value():
    characteristic = hap_compatibility.Characteristic(
        "Active",
        UUID("000000B0-0000-1000-8000-0026BB765291"),
        {"Format": "uint8", "Permissions": ["pr", "pw", "ev"]},
    )
    characteristic.delegate = _WaitingDelegate()

    with pytest.raises(RuntimeError, match="without waiting"):
        characteristic.client_update_value(1)

    assert characteristic.value == 0
