from functools import partial

from pyhap.hap_crypto import hap_hkdf

from custom_components.homekit_secure_video.datastream.sessions import (
    HomeKitSecureVideoDataStreamSessionKeys,
    derive_session_keys,
)

SHARED_KEY = bytes(range(32))
CONTROLLER_SALT = bytes(range(32, 64))
DERIVE_KEY = partial(hap_hkdf, SHARED_KEY)


def test_keys_are_thirty_two_bytes_and_differ_per_direction():
    keys = derive_session_keys(DERIVE_KEY, CONTROLLER_SALT)

    assert len(keys.accessory_to_controller) == 32
    assert len(keys.controller_to_accessory) == 32
    assert len(keys.accessory_key_salt) == 32
    assert keys.accessory_to_controller != keys.controller_to_accessory


def test_every_session_gets_a_fresh_salt():
    first = derive_session_keys(DERIVE_KEY, CONTROLLER_SALT)
    second = derive_session_keys(DERIVE_KEY, CONTROLLER_SALT)

    assert first.accessory_key_salt != second.accessory_key_salt
    assert first.accessory_to_controller != second.accessory_to_controller


def test_keys_are_reproducible_from_the_same_salts():
    keys = derive_session_keys(DERIVE_KEY, CONTROLLER_SALT)
    repeated = HomeKitSecureVideoDataStreamSessionKeys(
        accessory_to_controller=b"",
        controller_to_accessory=b"",
        accessory_key_salt=keys.accessory_key_salt,
    )
    assert keys.accessory_to_controller == hap_hkdf(
        SHARED_KEY,
        CONTROLLER_SALT + repeated.accessory_key_salt,
        b"HDS-Read-Encryption-Key",
    )


def test_a_controller_without_a_hap_session_gets_no_keys():
    assert derive_session_keys(lambda _salt, _info: None, CONTROLLER_SALT) is None


def test_the_keys_never_show_up_in_a_log():
    keys = derive_session_keys(DERIVE_KEY, CONTROLLER_SALT)

    assert repr(keys) == "HomeKitSecureVideoDataStreamSessionKeys()"
