from pathlib import Path

from custom_components.homekit_secure_video.storage import (
    async_remove_pairing_file,
    pairing_file,
)


async def test_the_pairing_of_an_entry_has_its_own_file(hass, hass_config_dir):
    file = pairing_file(hass, "entry")
    assert file == Path(hass_config_dir, ".storage", "homekit_secure_video.entry.state")

    file.write_text("{}", encoding="utf-8")
    await async_remove_pairing_file(hass, "entry")
    await async_remove_pairing_file(hass, "entry")

    assert not file.exists()
