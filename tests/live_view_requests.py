"""The TLVs a controller writes to negotiate, start and stop a live view."""

import struct

from pyhap import tlv
from pyhap.util import to_base64_str

SRTP_KEY = bytes(range(16))
SRTP_SALT = bytes(range(14))


def endpoints(session):
    """Say where the packets of a session go."""
    srtp = tlv.encode(b"\x01", b"\x00", b"\x02", SRTP_KEY, b"\x03", SRTP_SALT)
    address = tlv.encode(
        b"\x01",
        b"\x00",
        b"\x02",
        b"192.0.2.20",
        b"\x03",
        struct.pack("<H", 50001),
        b"\x04",
        struct.pack("<H", 50002),
    )
    return to_base64_str(
        tlv.encode(
            b"\x01", session.bytes, b"\x03", address, b"\x04", srtp, b"\x05", srtp
        )
    )


def start(session):
    return _select(session, b"\x01", b"\x02", _video(1280, 720))


def reconfigure(session):
    return _select(session, b"\x04", b"\x02", _video(640, 360))


def stop(session):
    return _select(session, b"\x00")


def _video(width, height):
    attributes = tlv.encode(
        b"\x01",
        struct.pack("<H", width),
        b"\x02",
        struct.pack("<H", height),
        b"\x03",
        b"\x1e",
    )
    rtp = tlv.encode(
        b"\x01",
        b"\x63",
        b"\x02",
        struct.pack("<I", 1234),
        b"\x03",
        struct.pack("<H", 299),
    )
    codec = tlv.encode(b"\x01", b"\x01", b"\x02", b"\x02")
    return tlv.encode(b"\x02", codec, b"\x03", attributes, b"\x04", rtp)


def _select(session, command, *video):
    control = tlv.encode(b"\x01", session.bytes, b"\x02", command)
    return to_base64_str(tlv.encode(b"\x01", control, *video))
