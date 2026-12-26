"""The controller side of a HAP connection: pair-verify, requests and events."""

import asyncio
import json
import struct
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
    X25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from pyhap import tlv
from pyhap.hap_crypto import hap_hkdf

# What HAP-python stores about an accessory this controller paired with, and the
# keys the controller has to prove that with.
PAIRING_FILE = Path(__file__).parent / "fixtures" / "pairing_file.json"
PAIRING = json.loads(PAIRING_FILE.read_text(encoding="utf-8"))
CONTROLLER = "4b1d2c3a-0000-4000-8000-000000000001"
CONTROLLER_KEY = Ed25519PrivateKey.from_private_bytes(bytes(range(64, 96)))
FRAME_LENGTH = 1024
TIMEOUT_SECONDS = 5


class HapConnection:
    """
    A connection of a paired controller, as the Home app or a hub opens it.

    It finds everything by type, and ``events`` collects what the accessory sent
    without being asked.
    """

    def __init__(self):
        self.events = []
        self.shared_key = None
        self._accessory = None
        self._answers = asyncio.Queue()
        self._received = b""
        self._encrypted = b""
        self._ciphers = None
        self._counters = {"in": 0, "out": 0}

    @classmethod
    async def open(cls, port):
        """Connect to loopback and prove who this controller is."""
        connection = cls()
        await connection._connect(port)
        await connection._verify()
        answer = await connection.request("GET", "/accessories")
        assert answer[0] == 200
        [connection._accessory] = json.loads(answer[1])["accessories"]
        return connection

    @property
    def peer(self):
        return self._writer.get_extra_info("sockname")

    @property
    def accessory(self):
        """What ``/accessories`` answered when the connection opened."""
        return self._accessory

    def characteristic(self, service_type, characteristic_type, position=0):
        return [
            characteristic
            for service in self._accessory["services"]
            for characteristic in service["characteristics"]
            if service["type"] == service_type
            and characteristic["type"] == characteristic_type
        ][position]

    async def read(self, *characteristics):
        """Return the status and the answered characteristics, by type."""
        ids = {self.characteristic(*types)["iid"]: types for types in characteristics}
        query = ",".join(f"1.{iid}" for iid in ids)
        status, body = await self.request("GET", f"/characteristics?id={query}")
        return status, {
            ids[item["iid"]]: item for item in json.loads(body)["characteristics"]
        }

    async def write(self, *writes, **request):
        """Write ``((service type, characteristic type), fields)`` in one request."""
        body = {
            "characteristics": [
                {"aid": 1, "iid": self.characteristic(*types)["iid"], **fields}
                for types, fields in writes
            ],
            **request,
        }
        status, answer = await self.request("PUT", "/characteristics", body)
        return status, json.loads(answer)["characteristics"] if answer else []

    async def request(self, method, target, body=None):
        content = b"" if body is None else json.dumps(body).encode()
        return await self._exchange(method, target, "application/hap+json", content)

    async def pairings(self, *fields):
        """Add, remove or list the controllers of the accessory."""
        status, body = await self._exchange(
            "POST",
            "/pairings",
            "application/pairing+tlv8",
            tlv.encode(b"\x06", b"\x01", *fields),
        )
        assert status == 200
        return tlv.decode(body)

    async def close(self):
        self._reading.cancel()
        self._writer.close()

    async def _connect(self, port):
        self._reader, self._writer = await asyncio.open_connection("127.0.0.1", port)
        self._reading = asyncio.get_running_loop().create_task(self._receive())

    async def _verify(self):
        """Exchange session keys, signed with the keys of the pairing."""
        ours = X25519PrivateKey.generate()
        our_public = ours.public_key().public_bytes_raw()
        answer = await self._pair_verify(b"\x06", b"\x01", b"\x03", our_public)
        their_public = answer[b"\x03"]
        self.shared_key = ours.exchange(X25519PublicKey.from_public_bytes(their_public))
        cipher = ChaCha20Poly1305(
            hap_hkdf(
                self.shared_key,
                b"Pair-Verify-Encrypt-Salt",
                b"Pair-Verify-Encrypt-Info",
            )
        )
        proof = tlv.decode(cipher.decrypt(b"\0\0\0\0PV-Msg02", answer[b"\x05"], b""))
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(PAIRING["public_key"])).verify(
            proof[b"\x0a"], their_public + proof[b"\x01"] + our_public
        )

        name = CONTROLLER.upper().encode()
        signature = CONTROLLER_KEY.sign(our_public + name + their_public)
        sealed = cipher.encrypt(
            b"\0\0\0\0PV-Msg03", tlv.encode(b"\x01", name, b"\x0a", signature), b""
        )
        # The accessory switches to the session keys right after this answer.
        answer = await self._pair_verify(b"\x06", b"\x03", b"\x05", sealed)
        assert answer == {b"\x06": b"\x04"}
        self._ciphers = {
            direction: ChaCha20Poly1305(
                hap_hkdf(self.shared_key, b"Control-Salt", b"Control-%s-Key" % kind)
            )
            for direction, kind in (
                ("in", b"Read-Encryption"),
                ("out", b"Write-Encryption"),
            )
        }

    async def _pair_verify(self, *fields):
        status, body = await self._exchange(
            "POST", "/pair-verify", "application/pairing+tlv8", tlv.encode(*fields)
        )
        assert status == 200
        return tlv.decode(body)

    async def _exchange(self, method, target, content_type, content):
        head = (
            f"{method} {target} HTTP/1.1\r\nHost: camera\r\n"
            f"Content-Type: {content_type}\r\nContent-Length: {len(content)}\r\n\r\n"
        )
        self._writer.write(self._encrypt(head.encode() + content))
        async with asyncio.timeout(TIMEOUT_SECONDS):
            return await self._answers.get()

    async def _receive(self):
        """Tell the events of the accessory from the answers to the requests."""
        while chunk := await self._reader.read(65536):
            self._received += self._decrypt(chunk)
            while (message := self._take_message()) is not None:
                protocol, status, body = message
                if protocol == "EVENT/1.0":
                    self.events.extend(json.loads(body)["characteristics"])
                else:
                    self._answers.put_nowait((status, body))

    def _take_message(self):
        head, separator, rest = self._received.partition(b"\r\n\r\n")
        if not separator:
            return None
        first, *lines = head.decode().split("\r\n")
        headers = dict(line.lower().split(": ", 1) for line in lines)
        length = int(headers.get("content-length", 0))
        if len(rest) < length:
            return None
        self._received = rest[length:]
        protocol, status, _reason = first.split(" ", 2)
        return protocol, int(status), rest[:length]

    def _encrypt(self, data):
        if self._ciphers is None:
            return data
        sealed = b""
        for start in range(0, len(data), FRAME_LENGTH):
            block = data[start : start + FRAME_LENGTH]
            length = struct.pack("<H", len(block))
            sealed += length + self._ciphers["out"].encrypt(
                self._nonce("out"), block, length
            )
        return sealed

    def _decrypt(self, data):
        if self._ciphers is None:
            return data
        self._encrypted += data
        opened = b""
        while len(self._encrypted) >= 2:
            length = self._encrypted[:2]
            end = 2 + int.from_bytes(length, "little") + 16
            if len(self._encrypted) < end:
                break
            opened += self._ciphers["in"].decrypt(
                self._nonce("in"), self._encrypted[2:end], length
            )
            self._encrypted = self._encrypted[end:]
        return opened

    def _nonce(self, direction):
        counter = self._counters[direction]
        self._counters[direction] += 1
        return struct.pack("<LQ", 0, counter)
