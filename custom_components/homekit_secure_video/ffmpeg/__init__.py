"""The ffmpeg processes: how they are told, how they end and what may be logged."""

from .error_lines import read_error_lines
from .h264 import (
    ENCODER,
    MAX_HOMEKIT_H264_LEVEL,
    PRESET,
    copy_arguments,
    level_name,
    profile_name,
)
from .process_end import PROCESS_END_SECONDS, async_end_process
from .redaction import describe_error, redact
from .task_factory import TaskFactory

__all__ = [
    "ENCODER",
    "MAX_HOMEKIT_H264_LEVEL",
    "PRESET",
    "PROCESS_END_SECONDS",
    "TaskFactory",
    "async_end_process",
    "copy_arguments",
    "describe_error",
    "level_name",
    "profile_name",
    "read_error_lines",
    "redact",
]
