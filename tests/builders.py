"""Values and stand-ins shared by the tests of the parts."""

import asyncio
import struct
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pyhap import tlv
from pyhap.util import to_base64_str


def selected_tlv(
    prebuffer=4000,
    fragment=4000,
    width=1920,
    height=1080,
    frame_rate=30,
    profile=2,
    level=2,
    bitrate=2000,
    iframe_interval=4000,
    audio_codec=0,
    channels=1,
    sample_rate=1,
    audio_bitrate=24,
    prebuffer_bytes=None,
) -> str:
    """Return the configuration a hub writes when it chooses one."""
    recording = tlv.encode(
        b"\x01",
        prebuffer_bytes
        if prebuffer_bytes is not None
        else struct.pack("<i", prebuffer),
        b"\x02",
        struct.pack("<q", 1),
        b"\x03",
        tlv.encode(
            b"\x01",
            b"\x00",
            b"\x02",
            tlv.encode(b"\x01", struct.pack("<i", fragment)),
        ),
    )
    video = tlv.encode(
        b"\x01",
        b"\x00",
        b"\x02",
        tlv.encode(
            b"\x01",
            bytes([profile]),
            b"\x02",
            bytes([level]),
            b"\x03",
            struct.pack("<i", bitrate),
            b"\x04",
            struct.pack("<i", iframe_interval),
        ),
        b"\x03",
        tlv.encode(
            b"\x01",
            struct.pack("<H", width),
            b"\x02",
            struct.pack("<H", height),
            b"\x03",
            bytes([frame_rate]),
        ),
    )
    audio = tlv.encode(
        b"\x01",
        bytes([audio_codec]),
        b"\x02",
        tlv.encode(
            b"\x01",
            bytes([channels]),
            b"\x02",
            b"\x00",
            b"\x03",
            bytes([sample_rate]),
            b"\x04",
            struct.pack("<I", audio_bitrate),
        ),
    )
    return to_base64_str(tlv.encode(b"\x01", recording, b"\x02", video, b"\x03", audio))


def write(service, name, value, connection=None):
    """Write a characteristic the way a paired controller would."""
    characteristic = service.get_characteristic(name)
    # A live accessory is the broker that fans notifications out; a service built
    # on its own has none, so one is stood in for.
    characteristic.broker = MagicMock()
    if not hasattr(characteristic, "dispatch_set"):
        return characteristic.client_update_value(value, connection)
    # HAP-python 6 stores the value, and awaits the delegate from its driver.
    characteristic.value = characteristic.to_valid_value(value)
    context = SimpleNamespace(characteristic=characteristic, connection=connection)
    return finish(characteristic.delegate.on_set(characteristic.value, context))


def read(service, name):
    """Read a characteristic the way a paired controller would."""
    characteristic = service.get_characteristic(name)
    if not hasattr(characteristic, "dispatch_get"):
        return characteristic.get_value()
    context = SimpleNamespace(characteristic=characteristic, connection=None)
    return finish(characteristic.delegate.on_get(context))


def finish(answer):
    """Return the answer of a delegate, none of which waits for anything."""
    with pytest.raises(StopIteration) as finished:
        answer.send(None)
    return finished.value.value


def create_task(coroutine, _name):
    """Stand in for the config entry, which owns the tasks."""
    return asyncio.get_running_loop().create_task(coroutine, eager_start=True)


def mp4_box(box_type: bytes, body: bytes = b"") -> bytes:
    return struct.pack(">I", 8 + len(body)) + box_type + body


class FakeProcess:
    """
    A child process whose pipes the test fills.

    ``ignores`` names the requests to leave it does not follow, and
    ``is_reported`` tells whether anyone ever learns that it left.
    """

    pid = 4242

    def __init__(self, stdout=b"", stderr=b"", *, ignores=(), is_reported=True):
        self.stdout = asyncio.StreamReader()
        self.stdout.feed_data(stdout)
        self.stderr = asyncio.StreamReader()
        self.stderr.feed_data(stderr)
        self.returncode = None
        self.requests = []
        self._ignores = ignores
        self._is_reported = is_reported
        self._left = asyncio.Event()

    def close_output(self):
        self.stdout.feed_eof()

    def leave(self, code):
        """End the process, which closes its pipes."""
        self.stdout.feed_eof()
        self.stderr.feed_eof()
        if self._is_reported:
            self.returncode = code
            self._left.set()

    def terminate(self):
        self._ask("terminate", 255)

    def kill(self):
        self._ask("kill", -9)

    async def wait(self):
        await self._left.wait()
        return self.returncode

    async def communicate(self):
        output, errors = await asyncio.gather(self.stdout.read(), self.stderr.read())
        await self.wait()
        return output, errors

    def _ask(self, request, code):
        self.requests.append(request)
        if request not in self._ignores:
            self.leave(code)
