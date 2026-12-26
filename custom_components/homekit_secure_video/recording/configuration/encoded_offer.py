"""The recording offer, encoded the way HomeKit reads it."""

import hashlib
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoEncodedOffer:
    """The values of the three characteristics that carry the offer."""

    camera: str
    video: str
    audio: str

    @property
    def fingerprint(self) -> str:
        """
        Return a digest of the whole offer, as advertised.

        A configuration HomeKit selected is only worth keeping while the offer
        it was selected from stands: restored against a different one it could
        name a resolution or a frame rate no longer advertised.
        """
        digest = hashlib.sha256()
        for value in (self.camera, self.video, self.audio):
            digest.update(value.encode())
        return digest.hexdigest()
