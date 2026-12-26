"""Reads the streams ffprobe reports."""

import json
from typing import TYPE_CHECKING

from ...const import LOGGER
from ...models import HomeKitSecureVideoSourceProfile

if TYPE_CHECKING:
    from ...models import JsonObject, JsonValue


def parse_source_profile(answer: bytes) -> HomeKitSecureVideoSourceProfile:
    """Return the first video and the first audio stream of the answer."""
    try:
        report: JsonValue = json.loads(answer or b"{}")
    except ValueError:
        LOGGER.warning("Could not read what the camera reported")
        return HomeKitSecureVideoSourceProfile()

    video = _first_stream(report, "video")
    audio = _first_stream(report, "audio")
    return HomeKitSecureVideoSourceProfile(
        video_codec=_text(video.get("codec_name")),
        video_profile=_text(video.get("profile")),
        video_level=_integer(video.get("level")),
        width=_integer(video.get("width")) or None,
        height=_integer(video.get("height")) or None,
        frame_rate=_frame_rate(_text(video.get("avg_frame_rate"))),
        audio_codec=_text(audio.get("codec_name")),
        audio_sample_rate=_integer(audio.get("sample_rate")),
    )


def _first_stream(report: JsonValue, kind: str) -> JsonObject:
    """Return the first stream of the kind that names its codec."""
    streams = report.get("streams") if isinstance(report, dict) else None
    for stream in streams if isinstance(streams, list) else []:
        if (
            isinstance(stream, dict)
            and stream.get("codec_type") == kind
            and stream.get("codec_name") is not None
        ):
            return stream
    return {}


def _text(value: JsonValue) -> str | None:
    """Return the value when it is a text."""
    return value if isinstance(value, str) else None


def _integer(value: JsonValue) -> int | None:
    """Return a whole number, which ffprobe also writes as a text."""
    if isinstance(value, str) and value.isdecimal():
        return int(value)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _frame_rate(rational: str | None) -> float | None:
    """Turn the "30/1" of ffprobe into a number."""
    numerator, separator, denominator = (rational or "").partition("/")
    if not separator:
        return None
    try:
        divisor = float(denominator)
        return round(float(numerator) / divisor, 2) if divisor else None
    except ValueError:
        return None
