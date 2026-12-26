"""Reads the limits stored in the options of the entry."""

from typing import TYPE_CHECKING

from ..const import DEFAULT_MAX_FPS, DEFAULT_MAX_HEIGHT, DEFAULT_MAX_WIDTH
from .offer_limits import HomeKitSecureVideoOfferLimits

if TYPE_CHECKING:
    from ..models import HomeKitSecureVideoOptionsData


def read_offer_limits(
    options: HomeKitSecureVideoOptionsData,
) -> HomeKitSecureVideoOfferLimits:
    """Return the limits; an older version of the flow stored them as texts."""
    return HomeKitSecureVideoOfferLimits(
        max_width=int(options.get("max_width", DEFAULT_MAX_WIDTH)),
        max_height=int(options.get("max_height", DEFAULT_MAX_HEIGHT)),
        max_fps=int(options.get("max_fps", DEFAULT_MAX_FPS)),
    )
