"""The stream of one camera entity."""

import asyncio
import logging
from typing import TYPE_CHECKING, Final

from homeassistant.components import camera
from homeassistant.exceptions import HomeAssistantError

from ..const import DOMAIN, LOGGER
from ..ffmpeg import describe_error
from ..models import HomeKitSecureVideoSourceProfile
from .source_probe import async_probe_source

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

# The integration of the camera may ask the camera, or its cloud, for the address.
ADDRESS_TIMEOUT_SECONDS: Final = 20
# A probe that timed out costs fifteen seconds, with the hub waiting on the other
# end. A camera that is not answering is not going to answer the next restart
# either, so the answer is reused until the camera has had time to come back.
PROBE_RETRY_SECONDS: Final = 600


class HomeKitSecureVideoCameraSource:
    """
    The stream of one camera entity, and what the camera is known to send.

    The live view and the recorder get theirs from outside, so neither of them
    assumes that both read the same camera.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        ffmpeg_binary: str,
        entity_id: str,
        profile: HomeKitSecureVideoSourceProfile | None = None,
    ) -> None:
        """Start from what the camera sent the last time it answered, if it did."""
        self._hass = hass
        self._ffmpeg_binary = ffmpeg_binary
        self._entity_id = entity_id
        self._profile = profile or HomeKitSecureVideoSourceProfile()
        self._probe_failed_at: float | None = None
        self._is_reported = False

    @property
    def ffmpeg_binary(self) -> str:
        """Return the program that reads the stream."""
        return self._ffmpeg_binary

    @property
    def entity_id(self) -> str:
        """Return the camera entity."""
        return self._entity_id

    @property
    def profile(self) -> HomeKitSecureVideoSourceProfile:
        """Return what the camera sends, as far as it answered."""
        return self._profile

    async def async_address(self) -> str | None:
        """
        Return the address of the stream, or None when the camera has none.

        Raises ``HomeAssistantError`` while the camera is not available, whatever
        its own integration raises: some let the errors of their library out.
        """
        try:
            async with asyncio.timeout(ADDRESS_TIMEOUT_SECONDS):
                return await camera.async_get_stream_source(self._hass, self._entity_id)
        except Exception as exception:  # noqa: BLE001 -- the camera may be of any integration
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="camera_not_available",
                translation_placeholders={
                    "camera": self._entity_id,
                    "error": describe_error(exception),
                },
            ) from None  # The traceback would print what the description left out.

    async def async_usable_address(self) -> str | None:
        """
        Return the address of the stream, or None after logging why there is none.

        Whoever needs the stream keeps asking, so only the first refusal of each
        outage is a warning.
        """
        try:
            address = await self.async_address()
        except HomeAssistantError as exception:
            placeholders = exception.translation_placeholders or {}
            self._report("is not available", placeholders.get("error", ""))
            return None
        if not address:
            self._report("cannot be used", "it has no stream source")
            return None
        self._is_reported = False
        return address

    async def async_identify(self) -> bool:
        """
        Learn what the camera sends, and return whether it has a stream at all.

        A camera that has one but does not answer the probe keeps what it sent the
        last time it did: the offer is built from the profile, and an offer that
        changes with every unanswered probe takes the negotiated recording
        configuration down with it. Raises ``HomeAssistantError`` while the camera
        is not available.
        """
        address = await self.async_address()
        if not address:
            LOGGER.warning(
                "Camera %s has no stream source; publishing it without knowing "
                "what it sends",
                self._entity_id,
            )
            self._profile = HomeKitSecureVideoSourceProfile()
            return False
        profile = await async_probe_source(self._ffmpeg_binary, address)
        if profile.is_known:
            self._profile = profile
        elif self._profile.is_known:
            LOGGER.warning(
                "Camera %s did not answer the probe; publishing it with what "
                "it sent last time",
                self._entity_id,
            )
        LOGGER.debug("Camera %s sends %s", self._entity_id, self._profile)
        return True

    async def async_probe(self) -> HomeKitSecureVideoSourceProfile:
        """Report what the camera sends right now, without keeping it."""
        address = await self.async_address()
        if not address:
            return HomeKitSecureVideoSourceProfile()
        return await async_probe_source(self._ffmpeg_binary, address)

    async def async_has_audio(self, address: str) -> bool:
        """
        Return whether the camera has an audio track to map.

        The profile known since the accessory was published answers this. Probing
        again would cost another ffprobe, with the hub waiting, on every start of a
        recorder that restarts on its own. Only a profile whose probe failed is
        worth asking again: an answer is kept for good, and a camera that does not
        answer is left alone until it has had time to come back.
        """
        if self._profile.is_known:
            return self._profile.has_audio

        now = asyncio.get_running_loop().time()
        failed_at = self._probe_failed_at
        if failed_at is not None and now - failed_at < PROBE_RETRY_SECONDS:
            return False

        profile = await async_probe_source(self._ffmpeg_binary, address)
        if not profile.is_known:
            self._probe_failed_at = now
            return False

        self._profile = profile
        self._probe_failed_at = None
        return profile.has_audio

    def _report(self, problem: str, reason: str) -> None:
        """Log why the stream cannot be read, once per outage."""
        level = logging.DEBUG if self._is_reported else logging.WARNING
        self._is_reported = True
        LOGGER.log(level, "Camera %s %s: %s", self._entity_id, problem, reason)
