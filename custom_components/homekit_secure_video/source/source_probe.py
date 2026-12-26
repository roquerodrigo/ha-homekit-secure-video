"""Asks ffprobe what a camera sends."""

import asyncio
from pathlib import PurePath
from typing import Final

from ..const import LOGGER
from ..ffmpeg import async_end_process
from ..models import HomeKitSecureVideoSourceProfile
from .parsers import parse_source_profile

PROBE_TIMEOUT_SECONDS: Final = 15


def _ffprobe_binary(ffmpeg_binary: str) -> str:
    """
    Return the ffprobe that sits beside the configured ffmpeg.

    Only the file name is rewritten: a build whose directory also carries the
    word (``/usr/lib/jellyfin-ffmpeg/ffmpeg``) would otherwise be turned into a
    directory that does not exist.
    """
    path = PurePath(ffmpeg_binary)
    return str(path.with_name(path.name.replace("ffmpeg", "ffprobe")))


async def async_probe_source(
    ffmpeg_binary: str, input_source: str
) -> HomeKitSecureVideoSourceProfile:
    """Return what the camera sends, or an empty profile when it does not answer."""
    transport = ["-rtsp_transport", "tcp"] if input_source.startswith("rtsp://") else []
    try:
        process = await asyncio.create_subprocess_exec(
            _ffprobe_binary(ffmpeg_binary),
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,profile,level,width,height,avg_frame_rate,sample_rate",
            "-of",
            "json",
            *transport,
            input_source,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except OSError as exception:
        LOGGER.error("Failed to start ffprobe: %s", exception.strerror)
        return HomeKitSecureVideoSourceProfile()

    try:
        async with asyncio.timeout(PROBE_TIMEOUT_SECONDS):
            answer, _ = await process.communicate()
    except TimeoutError:
        LOGGER.warning("Probing the camera timed out")
        return HomeKitSecureVideoSourceProfile()
    finally:
        await async_end_process(process)

    return parse_source_profile(answer)
