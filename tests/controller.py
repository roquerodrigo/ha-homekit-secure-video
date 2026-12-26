"""What a paired controller reads and writes, without the connection."""

import json
import struct
from uuid import uuid4

from pyhap import tlv
from pyhap.util import to_base64_str

PEER = ("192.0.2.20", 50000)
SRTP_KEY = bytes(range(16))
SRTP_SALT = bytes(range(14))


class Controller:
    """A controller that finds everything by type, as HomeKit does."""

    def __init__(self, driver):
        self._driver = driver

    @property
    def accessory(self):
        return json.loads(json.dumps(self._driver.get_accessories()))["accessories"][0]

    def iid(self, service_type, characteristic_type, position=0):
        return [
            characteristic["iid"]
            for service in self.accessory["services"]
            for characteristic in service["characteristics"]
            if service["type"] == service_type
            and characteristic["type"] == characteristic_type
        ][position]

    def write(self, *writes):
        """Write ``(service type, characteristic type, value)`` in one request."""
        return self._driver.set_characteristics(
            {
                "characteristics": [
                    {
                        "aid": 1,
                        "iid": self.iid(service_type, characteristic_type),
                        "value": value,
                    }
                    for service_type, characteristic_type, value in writes
                ]
            },
            PEER,
        )

    def read(self, *characteristics):
        answer = self._driver.get_characteristics(
            [f"1.{self.iid(*types)}" for types in characteristics]
        )
        return [item.get("value") for item in answer["characteristics"]]

    def set_up_endpoints(self):
        """Negotiate where a live view goes, and return its session."""
        session = uuid4()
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
        value = tlv.encode(
            b"\x01", session.bytes, b"\x03", address, b"\x04", srtp, b"\x05", srtp
        )
        self.write(("110", "118", to_base64_str(value)))
        return session

    def start_live_view(self, session):
        attributes = tlv.encode(
            b"\x01",
            struct.pack("<H", 1280),
            b"\x02",
            struct.pack("<H", 720),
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
        video = tlv.encode(b"\x02", codec, b"\x03", attributes, b"\x04", rtp)
        self._select(session, b"\x01", b"\x02", video)

    def stop_live_view(self, session):
        self._select(session, b"\x00")

    @property
    def live_view_is_available(self):
        """Whether the first of the live view slots is free."""
        [status] = self.read(("110", "120"))
        return tlv.decode(status, from_base64=True)[b"\x01"] == b"\x00"

    def _select(self, session, command, *video):
        control = tlv.encode(b"\x01", session.bytes, b"\x02", command)
        value = tlv.encode(b"\x01", control, *video)
        self.write(("110", "117", to_base64_str(value)))
