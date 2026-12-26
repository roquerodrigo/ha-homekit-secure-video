import struct

import pytest
from pyhap import tlv
from pyhap.util import to_base64_str

from custom_components.homekit_secure_video.recording.configuration import (
    HomeKitSecureVideoAudioSampleRate,
    HomeKitSecureVideoRecordingAudioCodec,
    parse_selected_configuration,
)
from custom_components.homekit_secure_video.recording.exceptions import (
    HomeKitSecureVideoRecordingError,
)

from ...builders import selected_tlv


def test_selected_configuration_is_parsed():
    configuration = parse_selected_configuration(selected_tlv())

    assert configuration.prebuffer_milliseconds == 4000
    assert configuration.fragment_milliseconds == 4000
    assert configuration.width == 1920
    assert configuration.height == 1080
    assert configuration.frame_rate == 30
    assert configuration.video_profile == 2
    assert configuration.video_level == 2
    assert configuration.video_bitrate_kbps == 2000
    assert configuration.iframe_interval_milliseconds == 4000
    assert configuration.audio_codec == HomeKitSecureVideoRecordingAudioCodec.AAC_LC
    assert configuration.audio_channels == 1
    assert configuration.audio_sample_rate == HomeKitSecureVideoAudioSampleRate.KHZ_16
    assert configuration.audio_bitrate_kbps == 24


def test_selected_configuration_resolves_the_sample_rate_in_hertz():
    configuration = parse_selected_configuration(selected_tlv(sample_rate=5))

    assert configuration.audio_sample_rate.hertz == 48000


def test_selected_configuration_parses_aac_eld():
    configuration = parse_selected_configuration(selected_tlv(audio_codec=1))

    assert configuration.audio_codec == HomeKitSecureVideoRecordingAudioCodec.AAC_ELD


def test_selected_configuration_rejects_a_missing_section():
    without_video = to_base64_str(tlv.encode(b"\x01", tlv.encode(b"\x01", b"\x00")))

    with pytest.raises(HomeKitSecureVideoRecordingError, match="no field"):
        parse_selected_configuration(without_video)


def test_selected_configuration_rejects_a_malformed_blob():
    with pytest.raises(HomeKitSecureVideoRecordingError, match="malformed"):
        parse_selected_configuration(to_base64_str(b"\x01"))


def test_selected_configuration_rejects_a_short_numeric_field():
    truncated = selected_tlv(prebuffer_bytes=b"\x10\x27")

    with pytest.raises(HomeKitSecureVideoRecordingError, match="expected 4"):
        parse_selected_configuration(truncated)


def test_selected_configuration_rejects_an_empty_field():
    broken = to_base64_str(
        tlv.encode(
            b"\x01",
            tlv.encode(b"\x01", struct.pack("<i", 4000)),
            b"\x02",
            tlv.encode(b"\x01", b""),
            b"\x03",
            tlv.encode(b"\x01", b"\x00"),
        )
    )

    with pytest.raises(HomeKitSecureVideoRecordingError):
        parse_selected_configuration(broken)


def test_selected_configuration_rejects_an_unknown_audio_codec():
    with pytest.raises(
        HomeKitSecureVideoRecordingError, match="unsupported audio codec"
    ):
        parse_selected_configuration(selected_tlv(audio_codec=9))


def test_selected_configuration_rejects_an_unknown_sample_rate():
    with pytest.raises(
        HomeKitSecureVideoRecordingError, match="unsupported audio sample rate"
    ):
        parse_selected_configuration(selected_tlv(sample_rate=9))
