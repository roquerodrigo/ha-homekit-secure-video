import asyncio
import struct

import pytest

from custom_components.homekit_secure_video.recording.encoding.fragmented_mp4 import (
    read_segments,
)
from custom_components.homekit_secure_video.recording.exceptions import (
    HomeKitSecureVideoRecordingError,
)

from ...builders import mp4_box


async def _collect(payload: bytes) -> list[tuple[bool, bytes]]:
    reader = asyncio.StreamReader()
    reader.feed_data(payload)
    reader.feed_eof()
    return [segment async for segment in read_segments(reader)]


async def test_initialization_segment_is_ftyp_plus_moov():
    segments = await _collect(mp4_box(b"ftyp", b"iso5") + mp4_box(b"moov", b"header"))

    assert len(segments) == 1
    is_initialization, payload = segments[0]
    assert is_initialization
    assert payload == mp4_box(b"ftyp", b"iso5") + mp4_box(b"moov", b"header")


async def test_each_moof_mdat_pair_is_one_fragment():
    stream = (
        mp4_box(b"ftyp")
        + mp4_box(b"moov")
        + mp4_box(b"moof", b"a")
        + mp4_box(b"mdat", b"video")
        + mp4_box(b"moof", b"b")
        + mp4_box(b"mdat", b"more")
    )

    segments = await _collect(stream)

    assert [is_init for is_init, _ in segments] == [True, False, False]
    assert segments[1][1] == mp4_box(b"moof", b"a") + mp4_box(b"mdat", b"video")


async def test_a_large_box_uses_the_64_bit_size():
    body = b"x" * 20
    large = struct.pack(">I", 1) + b"mdat" + struct.pack(">Q", 16 + len(body)) + body
    stream = mp4_box(b"moof") + large

    segments = await _collect(stream)

    assert segments[0][1].endswith(body)


async def test_a_truncated_box_ends_the_stream():
    assert await _collect(mp4_box(b"moof") + b"\x00\x00") == []


async def test_a_negative_box_size_is_rejected():
    with pytest.raises(HomeKitSecureVideoRecordingError, match="declares"):
        await _collect(struct.pack(">I", 4) + b"moof")
