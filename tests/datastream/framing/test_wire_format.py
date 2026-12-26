import pytest

from custom_components.homekit_secure_video.datastream.exceptions import (
    HomeKitSecureVideoDataStreamError,
)
from custom_components.homekit_secure_video.datastream.framing import (
    HomeKitSecureVideoDataStreamFrame,
    build_header,
    split_frames,
)


def _raw(frame):
    return frame.header + frame.ciphertext + frame.auth_tag


def test_header_encodes_a_twenty_four_bit_length():
    assert build_header(1) == b"\x01\x00\x00\x01"
    assert build_header(0x10000) == b"\x01\x01\x00\x00"


def test_header_rejects_an_oversized_payload():
    with pytest.raises(HomeKitSecureVideoDataStreamError, match="exceeds"):
        build_header(0x100000)


def test_split_frames_keeps_a_partial_frame_in_the_buffer():
    frame = HomeKitSecureVideoDataStreamFrame(
        header=build_header(4), ciphertext=b"abcd", auth_tag=b"t" * 16
    )
    frames, remaining = split_frames(_raw(frame)[:-1])

    assert frames == []
    assert remaining == _raw(frame)[:-1]


def test_split_frames_returns_every_complete_frame():
    first = HomeKitSecureVideoDataStreamFrame(
        header=build_header(2), ciphertext=b"ab", auth_tag=b"1" * 16
    )
    second = HomeKitSecureVideoDataStreamFrame(
        header=build_header(3), ciphertext=b"cde", auth_tag=b"2" * 16
    )

    frames, remaining = split_frames(_raw(first) + _raw(second) + b"\x01")

    assert [frame.ciphertext for frame in frames] == [b"ab", b"cde"]
    assert remaining == b"\x01"


def test_split_frames_rejects_an_unknown_frame_type():
    with pytest.raises(HomeKitSecureVideoDataStreamError, match="frame type"):
        split_frames(b"\x02\x00\x00\x01")
