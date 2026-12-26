"""What HomeKit is offered to watch and to record."""

from .catalogue import (
    RECORDING_RESOLUTIONS,
    SQUARE_RECORDING_RESOLUTIONS,
    SUPPORTED_RESOLUTIONS,
    catalogue_for_source,
)
from .live_offer import build_live_offer
from .options_reader import read_offer_limits
from .recording_offer import build_recording_offer

__all__ = [
    "RECORDING_RESOLUTIONS",
    "SQUARE_RECORDING_RESOLUTIONS",
    "SUPPORTED_RESOLUTIONS",
    "build_live_offer",
    "build_recording_offer",
    "catalogue_for_source",
    "read_offer_limits",
]
