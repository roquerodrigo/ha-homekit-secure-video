from custom_components.homekit_secure_video.storage import (
    HomeKitSecureVideoRecordingStateStore,
)

KEY = "homekit_secure_video.entry.recording"
STATE = {"selected_configuration": "AQ==", "source_profile": None}


async def test_a_burst_is_written_once_before_it_goes_away(hass, hass_storage):
    store = HomeKitSecureVideoRecordingStateStore(hass, "entry")

    store.save({**STATE, "selected_configuration": "Ag=="})
    store.save(STATE)
    assert KEY not in hass_storage
    await store.async_flush()

    assert hass_storage[KEY]["version"] == 1
    assert hass_storage[KEY]["data"] == STATE
    assert await store.async_load() == STATE


async def test_nothing_waiting_writes_nothing(hass, hass_storage):
    await HomeKitSecureVideoRecordingStateStore(hass, "entry").async_flush()

    assert KEY not in hass_storage


async def test_what_was_waiting_does_not_come_back(hass, hass_storage):
    store = HomeKitSecureVideoRecordingStateStore(hass, "entry")
    store.save(STATE)

    await store.async_remove()
    await store.async_flush()

    assert await store.async_load() is None
    assert KEY not in hass_storage
