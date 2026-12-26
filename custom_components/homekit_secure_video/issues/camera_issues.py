"""The issues of a camera Home Assistant cannot serve to HomeKit."""

from typing import TYPE_CHECKING, Final, cast

from ..const import DEFAULT_REENCODE
from ..offer import (
    RECORDING_RESOLUTIONS,
    SQUARE_RECORDING_RESOLUTIONS,
    catalogue_for_source,
)
from .issue import async_apply_issue, async_withdraw_issue

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import (
        HomeKitSecureVideoConfigEntry,
        HomeKitSecureVideoOptionsData,
        HomeKitSecureVideoSourceProfile,
    )

NO_STREAM_SOURCE: Final = "no_stream_source"
UNSUPPORTED_CODEC: Final = "unsupported_codec"
OVERSIZED_SOURCE: Final = "oversized_source"
RECORDER_UNAVAILABLE: Final = "recorder_unavailable"

SUPPORTED_VIDEO_CODEC: Final = "h264"


def async_review_camera_source(
    hass: HomeAssistant,
    entry: HomeKitSecureVideoConfigEntry,
    profile: HomeKitSecureVideoSourceProfile,
    *,
    has_stream_source: bool,
) -> None:
    """
    Raise or withdraw the issues the stream of the camera warrants.

    Every issue is evaluated again on each start, so a camera that is pointed at
    another stream clears its own issue on the next reload.
    """
    options = cast("HomeKitSecureVideoOptionsData", entry.options)
    is_copied = not options.get("reencode", DEFAULT_REENCODE)
    async_apply_issue(hass, entry, NO_STREAM_SOURCE, None if has_stream_source else {})
    _review_codec(hass, entry, profile, is_copied=is_copied)
    _review_picture_size(hass, entry, profile, is_copied=is_copied)


def async_review_recorder_health(
    hass: HomeAssistant,
    entry: HomeKitSecureVideoConfigEntry,
    *,
    failing: bool,
) -> None:
    """
    Report a camera whose recorder cannot stay up, and withdraw it when it can.

    Nothing else surfaces it: the hub keeps asking, every answer is a rejection at
    debug level, and the camera quietly records nothing.
    """
    async_apply_issue(hass, entry, RECORDER_UNAVAILABLE, {} if failing else None)


def async_clear_issues(hass: HomeAssistant, entry_id: str) -> None:
    """Withdraw every issue of an entry that is going away."""
    for issue in (
        NO_STREAM_SOURCE,
        UNSUPPORTED_CODEC,
        OVERSIZED_SOURCE,
        RECORDER_UNAVAILABLE,
    ):
        async_withdraw_issue(hass, entry_id, issue)


def _review_codec(
    hass: HomeAssistant,
    entry: HomeKitSecureVideoConfigEntry,
    profile: HomeKitSecureVideoSourceProfile,
    *,
    is_copied: bool,
) -> None:
    """
    Report video HomeKit gets in a codec it does not play.

    Re-encoding turns any codec into H.264, and a recording is re-encoded whatever
    the option, so only live video copied from the camera is a problem.
    """
    codec = profile.video_codec
    is_unsupported = is_copied and codec not in (None, SUPPORTED_VIDEO_CODEC)
    async_apply_issue(
        hass,
        entry,
        UNSUPPORTED_CODEC,
        {"codec": str(codec)} if is_unsupported else None,
    )


def _review_picture_size(
    hass: HomeAssistant,
    entry: HomeKitSecureVideoConfigEntry,
    profile: HomeKitSecureVideoSourceProfile,
    *,
    is_copied: bool,
) -> None:
    """
    Report a picture nothing scales down to what HomeKit negotiated.

    The limits of the entry narrow what is offered below the catalogue, so a copied
    stream is compared with the smaller of the two.
    """
    options = cast("HomeKitSecureVideoOptionsData", entry.options)
    width, height = profile.width, profile.height
    largest_width, largest_height, _ = catalogue_for_source(
        RECORDING_RESOLUTIONS, SQUARE_RECORDING_RESOLUTIONS, profile
    )[-1]
    largest_width = min(largest_width, int(options.get("max_width", largest_width)))
    largest_height = min(largest_height, int(options.get("max_height", largest_height)))
    is_oversized = (
        is_copied
        and width is not None
        and height is not None
        and (width > largest_width or height > largest_height)
    )
    async_apply_issue(
        hass,
        entry,
        OVERSIZED_SOURCE,
        {
            "source_resolution": f"{width}x{height}",
            "offered_resolution": f"{largest_width}x{largest_height}",
        }
        if is_oversized
        else None,
    )
