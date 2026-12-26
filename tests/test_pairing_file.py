"""
The file HAP-python keeps the pairing in, across the versions of HAP-python.

``fixtures/pairing_file.json`` is what 5.2.0 and 6.0.1 write, byte for byte, for a
camera with an administrator and a guest. Home Assistant brings HAP-python along, so
a pairing has to survive the update of Home Assistant and going back to the version
before.
"""

from uuid import UUID

from .hap_connection import PAIRING, PAIRING_FILE


async def test_the_pairing_is_taken_over(installation, paired):
    await installation.publish()

    state = installation.driver.state
    assert state.mac == PAIRING["mac"]
    assert {str(client): key.hex() for client, key in state.paired_clients.items()} == (
        PAIRING["paired_clients"]
    )
    administrator, guest = map(UUID, PAIRING["paired_clients"])
    assert state.is_admin(administrator)
    assert not state.is_admin(guest)
    assert state.private_key.private_bytes_raw().hex() == PAIRING["private_key"]


async def test_the_library_does_not_look_like_a_change_of_the_camera(
    installation, paired
):
    """A new version makes every controller read the accessory again."""
    await installation.publish()

    state = installation.driver.state
    assert state.accessories_hash == PAIRING["accessories_hash"]
    assert state.config_version == PAIRING["config_version"]
    advertised = installation.zeroconf.async_register_service.call_args.args[0]
    assert advertised.decoded_properties["c#"] == str(PAIRING["config_version"])


async def test_the_file_is_the_same_whichever_version_wrote_it(
    hass, installation, paired
):
    await installation.publish()
    paired.unlink()

    await hass.async_add_executor_job(installation.driver.persist)

    assert paired.read_bytes() == PAIRING_FILE.read_bytes().rstrip()
