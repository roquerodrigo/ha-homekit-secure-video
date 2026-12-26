from functools import partial

from pyhap.hap_crypto import hap_hkdf

from custom_components.homekit_secure_video.datastream.framing import (
    HomeKitSecureVideoDataStreamFrameCodec,
    split_frames,
)
from custom_components.homekit_secure_video.datastream.sessions import (
    HomeKitSecureVideoDataStreamSessionKeys,
    derive_session_keys,
)

SHARED_KEY = bytes(range(32))
CONTROLLER_SALT = bytes(range(32, 64))
DERIVE_KEY = partial(hap_hkdf, SHARED_KEY)


def _mirror(keys: HomeKitSecureVideoDataStreamSessionKeys):
    """Return the codec the controller would build from the same keys."""
    return HomeKitSecureVideoDataStreamFrameCodec(
        HomeKitSecureVideoDataStreamSessionKeys(
            accessory_to_controller=keys.controller_to_accessory,
            controller_to_accessory=keys.accessory_to_controller,
            accessory_key_salt=keys.accessory_key_salt,
        )
    )


def test_codec_round_trips_a_payload():
    keys = derive_session_keys(DERIVE_KEY, CONTROLLER_SALT)
    accessory = HomeKitSecureVideoDataStreamFrameCodec(keys)
    controller = _mirror(keys)

    frames, _ = split_frames(accessory.encrypt(b"payload"))

    assert controller.decrypt(frames[0]) == b"payload"


def test_codec_advances_the_nonce_per_frame():
    keys = derive_session_keys(DERIVE_KEY, CONTROLLER_SALT)
    accessory = HomeKitSecureVideoDataStreamFrameCodec(keys)
    controller = _mirror(keys)

    first = accessory.encrypt(b"one")
    second = accessory.encrypt(b"two")
    frames, _ = split_frames(first + second)

    assert [controller.decrypt(frame) for frame in frames] == [b"one", b"two"]


def test_codec_rejects_a_frame_out_of_order():
    keys = derive_session_keys(DERIVE_KEY, CONTROLLER_SALT)
    accessory = HomeKitSecureVideoDataStreamFrameCodec(keys)
    controller = _mirror(keys)

    accessory.encrypt(b"one")
    frames, _ = split_frames(accessory.encrypt(b"two"))

    assert controller.decrypt(frames[0]) is None


def test_codec_keeps_its_nonce_after_a_failed_decryption():
    keys = derive_session_keys(DERIVE_KEY, CONTROLLER_SALT)
    accessory = HomeKitSecureVideoDataStreamFrameCodec(keys)
    controller = _mirror(keys)
    other = HomeKitSecureVideoDataStreamFrameCodec(
        derive_session_keys(DERIVE_KEY, CONTROLLER_SALT)
    )

    frames, _ = split_frames(accessory.encrypt(b"payload"))
    assert other.decrypt(frames[0]) is None
    assert controller.decrypt(frames[0]) == b"payload"
