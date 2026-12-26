"""ffmpeg command that pushes a camera stream to a HomeKit controller."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from ..ffmpeg import ENCODER, PRESET, copy_arguments, level_name, profile_name

if TYPE_CHECKING:
    from .stream_request import HomeKitSecureVideoStreamRequest

VIDEO_PAYLOAD_TYPE = 99
# Also the audio packet size: RTP cannot split an Opus packet, so ffmpeg aborts
# the whole stream, video included, on any frame larger than the payload room
# left by the RTP and SRTP headers. A 60 ms frame at 24 kbps already is.
PACKET_SIZE = 1316
BITRATE_BUFFER_FACTOR = 4
KEYFRAME_INTERVAL_SECONDS = 2

DEFAULT_FPS = 30

# Opus is the only codec HomeKit offers that the Home Assistant ffmpeg build
# can produce: AAC-ELD needs libfdk_aac, which is not compiled in.
OPUS_CODEC = b"\x03"
AUDIO_ENCODER = "libopus"
DEFAULT_AUDIO_SAMPLE_RATE_KHZ = 24
DEFAULT_AUDIO_BITRATE_KBPS = 24
DEFAULT_AUDIO_PACKET_MILLISECONDS = 20
# HomeKit may ask for a 30 ms packet time, which libopus refuses outright; the
# closest frame it does accept, without exceeding what was asked, is used.
OPUS_FRAME_DURATIONS_MILLISECONDS: Final = (20, 40, 60)
DEFAULT_AUDIO_PAYLOAD_TYPE = 110
DEFAULT_AUDIO_CHANNELS = 1


@dataclass(frozen=True, slots=True)
class HomeKitSecureVideoLiveStreamCommand:
    """
    ffmpeg arguments that push a camera stream to a HomeKit controller.

    The video is re-encoded rather than copied. Copying is cheaper, but it
    hands HomeKit whatever the camera happens to send — a level, resolution or
    frame rate other than the one just negotiated — and HomeKit rejects a
    stream that does not match what it asked for.
    """

    input_source: str = field(repr=False)
    request: HomeKitSecureVideoStreamRequest
    reencode: bool = True
    source_level: int | None = None
    source_has_audio: bool = False

    @property
    def secrets(self) -> tuple[str, ...]:
        """Return the arguments that must never be logged."""
        audio = self.request.audio
        return (
            self.input_source,
            self.request.video.srtp_key,
            audio.srtp_key if audio else "",
        )

    @property
    def arguments(self) -> list[str]:
        """Return the full ffmpeg argument list, binary excluded."""
        return [
            *self._input_arguments,
            *self._video_arguments,
            self._destination(self.request.video.port),
            *self._audio_arguments,
        ]

    @property
    def _audio_arguments(self) -> list[str]:
        """
        Return a second output carrying the camera's audio, when there is any.

        HomeKit negotiates audio on its own port and SRTP key, so it is a
        separate output of the same ffmpeg process rather than a second one.
        """
        audio = self.request.audio
        if not self.source_has_audio or audio is None or audio.codec != OPUS_CODEC:
            return []
        sample_rate_khz = audio.sample_rate_khz or DEFAULT_AUDIO_SAMPLE_RATE_KHZ
        return [
            "-map",
            "0:a:0",
            "-vn",
            "-c:a",
            AUDIO_ENCODER,
            "-application",
            "lowdelay",
            "-ac",
            str(audio.channels or DEFAULT_AUDIO_CHANNELS),
            "-ar",
            str(sample_rate_khz * 1000),
            "-b:a",
            f"{audio.max_bitrate_kbps or DEFAULT_AUDIO_BITRATE_KBPS}k",
            "-frame_duration",
            str(
                _opus_frame_duration(
                    audio.packet_milliseconds or DEFAULT_AUDIO_PACKET_MILLISECONDS
                )
            ),
            "-payload_type",
            str(audio.payload_type or DEFAULT_AUDIO_PAYLOAD_TYPE),
            "-ssrc",
            str(audio.ssrc),
            "-f",
            "rtp",
            "-srtp_out_suite",
            "AES_CM_128_HMAC_SHA1_80",
            "-srtp_out_params",
            audio.srtp_key,
            self._destination(audio.port),
        ]

    @property
    def _input_arguments(self) -> list[str]:
        # ``-rtsp_transport`` is an option of the RTSP demuxer: ffmpeg refuses
        # to open the input at all when it is passed for any other source.
        transport = (
            ["-rtsp_transport", "tcp"]
            if self.input_source.startswith("rtsp://")
            else []
        )
        return [
            "-hide_banner",
            "-nostats",
            "-fflags",
            "+genpts",
            *transport,
            "-i",
            self.input_source,
        ]

    @property
    def _video_arguments(self) -> list[str]:
        if not self.reencode:
            return [
                "-map",
                "0:v:0",
                "-an",
                *copy_arguments(self.source_level),
                *self._destination_arguments,
            ]
        video = self.request.video
        max_bitrate = video.max_bitrate_kbps
        fps = video.frame_rate or DEFAULT_FPS
        return [
            "-map",
            "0:v:0",
            "-an",
            "-c:v",
            ENCODER,
            "-preset",
            PRESET,
            "-tune",
            "zerolatency",
            "-profile:v",
            profile_name(video.profile),
            "-level:v",
            level_name(video.level),
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-g",
            str(fps * KEYFRAME_INTERVAL_SECONDS),
            *self._scale_arguments,
            "-b:v",
            f"{max_bitrate}k",
            "-maxrate",
            f"{max_bitrate}k",
            "-bufsize",
            f"{max_bitrate * BITRATE_BUFFER_FACTOR}k",
            *self._destination_arguments,
        ]

    @property
    def _destination_arguments(self) -> list[str]:
        """Return the RTP and SRTP arguments the controller negotiated."""
        return [
            "-payload_type",
            str(VIDEO_PAYLOAD_TYPE),
            "-ssrc",
            str(self.request.video.ssrc),
            "-f",
            "rtp",
            "-srtp_out_suite",
            "AES_CM_128_HMAC_SHA1_80",
            "-srtp_out_params",
            self.request.video.srtp_key,
        ]

    @property
    def _scale_arguments(self) -> list[str]:
        """Scale to the negotiated size, keeping the source's aspect ratio."""
        width = self.request.video.width
        height = self.request.video.height
        if not width or not height:
            return []
        scale = (
            f"scale=w={width}:h={height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"
        )
        return ["-vf", scale]

    def _destination(self, port: int) -> str:
        """Return where one of the tracks goes."""
        return (
            f"srtp://{self.request.address}:{port}?rtcpport={port}"
            f"&localrtpport={port}&pkt_size={PACKET_SIZE}"
        )


def _opus_frame_duration(packet_time: int) -> int:
    """Return the libopus frame duration that fits HomeKit's packet time."""
    fitting = [
        duration
        for duration in OPUS_FRAME_DURATIONS_MILLISECONDS
        if duration <= packet_time
    ]
    return max(fitting) if fitting else OPUS_FRAME_DURATIONS_MILLISECONDS[0]
