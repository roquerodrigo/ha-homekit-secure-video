"""Writes the recording configurations the way HomeKit reads them."""

import struct
from typing import TYPE_CHECKING

from pyhap import tlv
from pyhap.util import to_base64_str

from .audio_bitrate_mode import HomeKitSecureVideoAudioBitrateMode
from .encoded_offer import HomeKitSecureVideoEncodedOffer
from .media_container_type import HomeKitSecureVideoMediaContainerType
from .tags import (
    TAG_AUDIO_BITRATE_MODE,
    TAG_AUDIO_CHANNELS,
    TAG_AUDIO_CODEC_CONFIGURATION,
    TAG_AUDIO_CODEC_PARAMETERS,
    TAG_AUDIO_CODEC_TYPE,
    TAG_AUDIO_SAMPLE_RATE,
    TAG_EVENT_TRIGGER_OPTIONS,
    TAG_FRAGMENT_LENGTH,
    TAG_FRAME_RATE,
    TAG_IMAGE_HEIGHT,
    TAG_IMAGE_WIDTH,
    TAG_MEDIA_CONTAINER_CONFIGURATIONS,
    TAG_MEDIA_CONTAINER_PARAMETERS,
    TAG_MEDIA_CONTAINER_TYPE,
    TAG_PREBUFFER_LENGTH,
    TAG_VIDEO_ATTRIBUTES,
    TAG_VIDEO_CODEC_CONFIGURATION,
    TAG_VIDEO_CODEC_PARAMETERS,
    TAG_VIDEO_CODEC_TYPE,
    TAG_VIDEO_LEVEL,
    TAG_VIDEO_PROFILE_ID,
)
from .video_codec import HomeKitSecureVideoRecordingVideoCodec

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .supported_configuration import HomeKitSecureVideoSupportedConfiguration


def encode_offer(
    configuration: HomeKitSecureVideoSupportedConfiguration,
) -> HomeKitSecureVideoEncodedOffer:
    """Write the offer as the three values HomeKit reads."""
    return HomeKitSecureVideoEncodedOffer(
        camera=_encode_camera(configuration),
        video=_encode_video(configuration),
        audio=_encode_audio(configuration),
    )


def _encode_camera(
    configuration: HomeKitSecureVideoSupportedConfiguration,
) -> str:
    """Return the SupportedCameraRecordingConfiguration value."""
    trigger_mask = 0
    for trigger in configuration.event_triggers:
        trigger_mask |= int(trigger)

    container = tlv.encode(
        TAG_MEDIA_CONTAINER_TYPE,
        bytes([HomeKitSecureVideoMediaContainerType.FRAGMENTED_MP4]),
        TAG_MEDIA_CONTAINER_PARAMETERS,
        tlv.encode(
            TAG_FRAGMENT_LENGTH,
            struct.pack("<i", configuration.fragment_milliseconds),
        ),
    )
    return to_base64_str(
        tlv.encode(
            TAG_PREBUFFER_LENGTH,
            struct.pack("<i", configuration.prebuffer_milliseconds),
            TAG_EVENT_TRIGGER_OPTIONS,
            struct.pack("<q", trigger_mask),
            TAG_MEDIA_CONTAINER_CONFIGURATIONS,
            container,
        )
    )


def _encode_video(
    configuration: HomeKitSecureVideoSupportedConfiguration,
) -> str:
    """Return the SupportedVideoRecordingConfiguration value."""
    parameters = tlv.encode(
        *_repeated(
            TAG_VIDEO_PROFILE_ID, [bytes([p]) for p in configuration.video_profiles]
        ),
        *_repeated(
            TAG_VIDEO_LEVEL, [bytes([level]) for level in configuration.video_levels]
        ),
    )
    attributes = [
        tlv.encode(
            TAG_IMAGE_WIDTH,
            struct.pack("<H", width),
            TAG_IMAGE_HEIGHT,
            struct.pack("<H", height),
            TAG_FRAME_RATE,
            struct.pack("<B", frame_rate),
        )
        for width, height, frame_rate in configuration.resolutions
    ]
    codec_configuration = tlv.encode(
        TAG_VIDEO_CODEC_TYPE,
        bytes([HomeKitSecureVideoRecordingVideoCodec.H264]),
        TAG_VIDEO_CODEC_PARAMETERS,
        parameters,
        *_repeated(TAG_VIDEO_ATTRIBUTES, attributes),
    )
    return to_base64_str(tlv.encode(TAG_VIDEO_CODEC_CONFIGURATION, codec_configuration))


def _encode_audio(
    configuration: HomeKitSecureVideoSupportedConfiguration,
) -> str:
    """Return the SupportedAudioRecordingConfiguration value."""
    configurations = [
        tlv.encode(
            TAG_AUDIO_CODEC_TYPE,
            bytes([codec]),
            TAG_AUDIO_CODEC_PARAMETERS,
            tlv.encode(
                TAG_AUDIO_CHANNELS,
                bytes([1]),
                TAG_AUDIO_BITRATE_MODE,
                bytes([HomeKitSecureVideoAudioBitrateMode.VARIABLE]),
                *_repeated(
                    TAG_AUDIO_SAMPLE_RATE,
                    [bytes([rate]) for rate in configuration.audio_sample_rates],
                ),
            ),
        )
        for codec in configuration.audio_codecs
    ]
    return to_base64_str(
        tlv.encode(*_repeated(TAG_AUDIO_CODEC_CONFIGURATION, configurations))
    )


def _repeated(tag: bytes, values: Sequence[bytes]) -> list[bytes]:
    """Flatten repeated values into the tag/value pairs pyhap's encoder takes."""
    pairs: list[bytes] = []
    for value in values:
        pairs.extend((tag, value))
    return pairs
