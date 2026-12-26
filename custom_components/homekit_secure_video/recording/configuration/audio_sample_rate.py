"""Audio sample rates of a recording."""

from enum import IntEnum


class HomeKitSecureVideoAudioSampleRate(IntEnum):
    """Sample rates HomeKit may pick, in the order it numbers them."""

    KHZ_8 = 0
    KHZ_16 = 1
    KHZ_24 = 2
    KHZ_32 = 3
    KHZ_44_1 = 4
    KHZ_48 = 5

    @property
    def hertz(self) -> int:
        """Return the sample rate in hertz."""
        return (8000, 16000, 24000, 32000, 44100, 48000)[self]
