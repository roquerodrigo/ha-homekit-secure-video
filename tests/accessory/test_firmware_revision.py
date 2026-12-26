import pytest

from custom_components.homekit_secure_video.accessory.firmware_revision import (
    firmware_revision,
)


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("1.2.3", "1.2.3"),
        ("0.3", "0.3"),
        ("2", "2"),
        ("1.2.3-beta.1", "1.0.0"),
        ("1.2.3.4", "1.0.0"),
        ("1.2.3\n", "1.0.0"),
        ("None", "1.0.0"),
        ("", "1.0.0"),
    ],
)
def test_the_revision_is_one_homekit_accepts(version, expected):
    assert firmware_revision(version) == expected
