"""The controller side of a HomeKit Data Stream connection."""

import asyncio

from custom_components.homekit_secure_video.datastream.framing import (
    HomeKitSecureVideoDataStreamFrameCodec,
    split_frames,
)
from custom_components.homekit_secure_video.datastream.messages import (
    HomeKitSecureVideoDataStreamMessage,
    decode_message,
    encode_message,
)
from custom_components.homekit_secure_video.datastream.sessions import (
    HomeKitSecureVideoDataStreamSessionKeys,
)


class DataStreamController:
    """The controller side of a HomeKit Data Stream connection."""

    def __init__(self, keys: HomeKitSecureVideoDataStreamSessionKeys) -> None:
        self._codec = HomeKitSecureVideoDataStreamFrameCodec(
            HomeKitSecureVideoDataStreamSessionKeys(
                accessory_to_controller=keys.controller_to_accessory,
                controller_to_accessory=keys.accessory_to_controller,
                accessory_key_salt=keys.accessory_key_salt,
            )
        )
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._buffer = b""
        self._frames = []

    async def async_connect(self, port: int) -> None:
        self._reader, self._writer = await asyncio.open_connection("127.0.0.1", port)

    async def async_send(self, message: HomeKitSecureVideoDataStreamMessage) -> None:
        assert self._writer is not None
        self._writer.write(self._codec.encrypt(encode_message(message)))
        await self._writer.drain()

    async def async_receive(self) -> HomeKitSecureVideoDataStreamMessage:
        assert self._reader is not None
        while not self._frames:
            chunk = await self._reader.read(4096)
            assert chunk, "connection closed"
            frames, self._buffer = split_frames(self._buffer + chunk)
            self._frames.extend(frames)
        payload = self._codec.decrypt(self._frames.pop(0))
        assert payload is not None
        return decode_message(payload)

    async def async_close(self) -> None:
        if self._writer is not None:
            self._writer.close()
