import pytest

from custom_components.homekit_secure_video.offer import read_offer_limits
from custom_components.homekit_secure_video.offer.offer_limits import (
    HomeKitSecureVideoOfferLimits,
)


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({}, (1920, 1080, 30)),
        ({"max_width": 1280, "max_height": 720, "max_fps": 15}, (1280, 720, 15)),
        # An older version of the flow stored what the dropdowns hand back.
        ({"max_width": "1280", "max_height": "720"}, (1280, 720, 30)),
    ],
)
def test_the_limits_are_numbers(options, expected):
    assert read_offer_limits(options) == HomeKitSecureVideoOfferLimits(*expected)
