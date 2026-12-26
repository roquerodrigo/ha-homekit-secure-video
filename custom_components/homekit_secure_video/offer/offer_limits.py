"""The limits the user sets on what HomeKit may ask for."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoOfferLimits:
    """The largest picture and the highest frame rate to offer."""

    max_width: int
    max_height: int
    max_fps: int
