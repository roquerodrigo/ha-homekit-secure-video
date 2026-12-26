"""Tells in the log how the stream of a camera reaches HomeKit."""

from typing import TYPE_CHECKING

from ..const import LOGGER
from ..ffmpeg import MAX_HOMEKIT_H264_LEVEL
from ..offer import (
    RECORDING_RESOLUTIONS,
    SQUARE_RECORDING_RESOLUTIONS,
    catalogue_for_source,
)

if TYPE_CHECKING:
    from .camera_source import HomeKitSecureVideoCameraSource


def log_unusable_source(
    source: HomeKitSecureVideoCameraSource, *, reencode: bool
) -> None:
    """Log the ways the camera's own stream cannot be handed to HomeKit."""
    _log_oversized(source, reencode=reencode)
    codec = source.profile.video_codec
    if codec is not None and codec != "h264":
        if reencode:
            LOGGER.info(
                "Camera %s sends %s; it is re-encoded to the H.264 HomeKit accepts",
                source.entity_id,
                codec,
            )
        else:
            LOGGER.warning(
                "Camera %s sends %s and re-encoding is off — HomeKit only "
                "plays H.264, so live video will not show. Switch the camera "
                "to H.264, or turn re-encoding on",
                source.entity_id,
                codec,
            )
    level = source.profile.video_level
    if level is not None and level > MAX_HOMEKIT_H264_LEVEL:
        LOGGER.info(
            "Camera %s sends H.264 level %.1f, above the %.1f HomeKit accepts; "
            "it is %s",
            source.entity_id,
            level / 10,
            MAX_HOMEKIT_H264_LEVEL / 10,
            "re-encoded to what HomeKit negotiated"
            if reencode
            else "passed through with its level rewritten",
        )


def _log_oversized(source: HomeKitSecureVideoCameraSource, *, reencode: bool) -> None:
    """Log a picture larger than any HomeKit is offered."""
    width = source.profile.width
    height = source.profile.height
    largest_width, largest_height, _ = catalogue_for_source(
        RECORDING_RESOLUTIONS, SQUARE_RECORDING_RESOLUTIONS, source.profile
    )[-1]
    if (
        width is None
        or height is None
        or (width <= largest_width and height <= largest_height)
    ):
        return
    if reencode:
        LOGGER.info(
            "Camera %s sends %dx%d, larger than the %dx%d HomeKit is "
            "offered; it is scaled down, which costs CPU — pointing this "
            "entry at a lower-resolution stream of the camera avoids that",
            source.entity_id,
            width,
            height,
            largest_width,
            largest_height,
        )
        return
    # Nothing scales it in copy mode, so HomeKit is handed a picture other than
    # the one it negotiated.
    LOGGER.warning(
        "Camera %s sends %dx%d, larger than the %dx%d HomeKit is "
        "offered, and re-encoding is off — HomeKit will get a picture "
        "it did not ask for. Point this entry at a lower-resolution "
        "stream of the camera, or turn re-encoding on",
        source.entity_id,
        width,
        height,
        largest_width,
        largest_height,
    )
