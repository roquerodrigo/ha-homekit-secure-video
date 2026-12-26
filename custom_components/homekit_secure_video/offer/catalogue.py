"""The picture sizes and rates HomeKit knows."""

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from ..models import HomeKitSecureVideoSourceProfile

# Width, height and frames per second.
type Resolution = tuple[int, int, int]

SQUARE_ASPECT_RATIO_THRESHOLD: Final = 0.95

APPLE_WATCH_RESOLUTION: Final[Resolution] = (320, 240, 15)

# The resolutions a controller may request for the live stream. HomeKit picks
# from this list in ways that do not always follow the display it renders on,
# so it mirrors what Scrypted offers rather than trying to be clever.
SUPPORTED_RESOLUTIONS: Final[tuple[Resolution, ...]] = (
    (3840, 2160, 30),
    (2880, 1620, 30),
    (2560, 1440, 30),
    (1920, 1080, 30),
    (1280, 720, 30),
    (960, 540, 30),
    (640, 360, 30),
    APPLE_WATCH_RESOLUTION,
)

SQUARE_SUPPORTED_RESOLUTIONS: Final[tuple[Resolution, ...]] = (
    (1440, 1440, 30),
    (1080, 1080, 30),
    (720, 720, 30),
    (480, 480, 30),
    APPLE_WATCH_RESOLUTION,
)

# HomeKit picks one configuration out of what the accessory offers, and it
# fails to pick at all when offered too much: Scrypted narrowed its own offer
# to these two resolutions and a single sample rate for exactly that reason.
# The Home app reports the failure as a generic "error updating this setting",
# on any mode change, not just recording.
RECORDING_RESOLUTIONS: Final[tuple[Resolution, ...]] = (
    (1280, 720, 30),
    (1920, 1080, 30),
)

SQUARE_RECORDING_RESOLUTIONS: Final[tuple[Resolution, ...]] = (
    (720, 720, 30),
    (1080, 1080, 30),
)


def catalogue_for_source(
    catalogue: tuple[Resolution, ...],
    square_catalogue: tuple[Resolution, ...],
    source_profile: HomeKitSecureVideoSourceProfile,
) -> tuple[Resolution, ...]:
    """
    Return the catalogue matching the shape of the camera's picture.

    A square picture squeezed into a 16:9 frame is mostly black bars, and
    HomeKit negotiates square frames as readily as 16:9 ones, so a square or
    near-square source is offered the square catalogue. A source of unknown
    shape keeps the 16:9 one: offering both would double what HomeKit is asked
    to choose from, and it fails to choose at all when offered too much.
    """
    width = source_profile.width
    height = source_profile.height
    if (
        width is not None
        and height is not None
        and min(width, height) / max(width, height) >= SQUARE_ASPECT_RATIO_THRESHOLD
    ):
        return square_catalogue
    return catalogue
