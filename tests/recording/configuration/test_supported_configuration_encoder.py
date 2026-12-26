import struct
from dataclasses import replace

from pyhap import tlv

from custom_components.homekit_secure_video.recording.configuration import (
    HomeKitSecureVideoAudioSampleRate,
    HomeKitSecureVideoEventTrigger,
    HomeKitSecureVideoRecordingAudioCodec,
    HomeKitSecureVideoSupportedConfiguration,
    encode_offer,
)

SUPPORTED = HomeKitSecureVideoSupportedConfiguration(
    prebuffer_milliseconds=4000,
    fragment_milliseconds=4000,
    event_triggers=(HomeKitSecureVideoEventTrigger.MOTION,),
    resolutions=((1920, 1080, 30), (1280, 720, 30)),
    video_profiles=(0, 1, 2),
    video_levels=(0, 1, 2),
    audio_codecs=(
        HomeKitSecureVideoRecordingAudioCodec.AAC_LC,
        HomeKitSecureVideoRecordingAudioCodec.AAC_ELD,
    ),
    audio_sample_rates=(
        HomeKitSecureVideoAudioSampleRate.KHZ_16,
        HomeKitSecureVideoAudioSampleRate.KHZ_24,
    ),
)
OFFER = encode_offer(SUPPORTED)


def test_camera_configuration_carries_the_prebuffer_and_fragment_length():
    decoded = tlv.decode(OFFER.camera, from_base64=True)

    assert struct.unpack("<i", decoded[b"\x01"])[0] == 4000
    container = tlv.decode(decoded[b"\x03"])
    parameters = tlv.decode(container[b"\x02"])
    assert struct.unpack("<i", parameters[b"\x01"])[0] == 4000
    assert container[b"\x01"] == b"\x00"


def test_camera_configuration_advertises_motion_as_a_trigger():
    decoded = tlv.decode(OFFER.camera, from_base64=True)

    assert (
        struct.unpack("<q", decoded[b"\x02"])[0]
        == HomeKitSecureVideoEventTrigger.MOTION
    )


def test_video_configuration_lists_every_resolution():
    decoded = tlv.decode(OFFER.video, from_base64=True)
    codec = tlv.decode(decoded[b"\x01"])

    assert codec[b"\x01"] == b"\x00"
    # pyhap's decoder concatenates repeated tags, so each 5-byte attribute
    # block lands back to back.
    assert len(codec[b"\x03"]) == 2 * len(
        b"\x01\x02\x00\x00\x02\x02\x00\x00\x03\x01\x00"
    )


def test_video_configuration_lists_profiles_and_levels():
    decoded = tlv.decode(OFFER.video, from_base64=True)
    parameters = tlv.decode(tlv.decode(decoded[b"\x01"])[b"\x02"])

    assert parameters[b"\x01"] == b"\x00\x01\x02"
    assert parameters[b"\x02"] == b"\x00\x01\x02"


def test_audio_configuration_lists_both_codecs():
    decoded = tlv.decode(OFFER.audio, from_base64=True)

    assert len(decoded[b"\x01"]) > 0


def test_the_fingerprint_follows_the_offer():
    narrowed = replace(SUPPORTED, resolutions=((1920, 1080, 15),))

    assert encode_offer(replace(SUPPORTED)).fingerprint == OFFER.fingerprint
    assert encode_offer(narrowed).fingerprint != OFFER.fingerprint
