"""Error raised when an OPACK payload cannot be encoded or decoded."""

from .data_stream_error import HomeKitSecureVideoDataStreamError


class HomeKitSecureVideoOpackError(HomeKitSecureVideoDataStreamError):
    """An OPACK payload could not be encoded or decoded."""
