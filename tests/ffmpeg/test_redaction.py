import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.homekit_secure_video.ffmpeg import describe_error, redact

CASES = [
    ("rtsp://admin:hunter2@192.0.2.10:554/stream", "rtsp://***@192.0.2.10:554/***"),
    (
        "-i rtsp://user:p%40ss@cam/live -c:v libx264",
        "-i rtsp://***@cam/*** -c:v libx264",
    ),
    ("rtsp://admin:hun@ter2@cam/live", "rtsp://***@cam/***"),
    ("rtsp://cam/live/a@b", "rtsp://***"),
    ("rtsp://admin:hun/ter2@cam/live", "rtsp://***"),
    ("rtsps://192.0.2.10:7441/aBcDeF0123456789", "rtsps://192.0.2.10:7441/***"),
    ("http://cam/flv?channel=0&user=admin&password=hunter2", "http://cam/***"),
    ("http://cam?token=abc123", "http://cam/***"),
    ("rtsp://192.0.2.10:554", "rtsp://192.0.2.10:554"),
    ("Opening 'rtsp://a:b@cam/live' failed", "Opening 'rtsp://***@cam/***' failed"),
    ("-srtp_out_suite AES -srtp_out_params c2VjcmV0 -f", None),
    ("nothing to hide", "nothing to hide"),
    ("", ""),
]


@pytest.mark.parametrize(("text", "expected"), CASES, ids=lambda case: str(case)[:40])
def test_only_the_scheme_and_the_host_of_an_address_are_left(text, expected):
    if expected is None:
        expected = "-srtp_out_suite AES -srtp_out_params *** -f"
    assert redact(text) == expected


def test_every_address_of_a_command_is_redacted():
    redacted = redact("ffmpeg -i rtsp://a:b@one/live -i rtsp://c:d@two/live pipe:1")

    assert redacted == "ffmpeg -i rtsp://***@one/*** -i rtsp://***@two/*** pipe:1"


def test_a_known_secret_is_redacted_whatever_it_holds():
    source = "rtsp://admin:hunter 2@cam/live"

    redacted = redact(f"open {source}: key c2VjcmV0", (source, "c2VjcmV0", ""))

    assert redacted == "open rtsp://***@cam/***: key ***"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('open "rtsp://admin:hunter 2\'s" failed', 'open "rtsp://***" failed'),
        ("open rtsp://admin:hunter", "open rtsp://***"),
        (
            "rtsp://admin:hunter 2's@cam/live?x=1 and more",
            "rtsp://***@cam/*** and more",
        ),
        ("srtp://192.0.2.20:50001?rtcpport=1", "srtp://192.0.2.20:50001/***"),
        ("rtsp://another:secret@host/x", "rtsp://***@host/***"),
    ],
)
def test_a_copy_of_a_known_address_that_was_cut_short_is_redacted(text, expected):
    assert redact(text, ("rtsp://admin:hunter 2's@cam/live",)) == expected


@pytest.mark.parametrize(
    ("exception", "expected"),
    [
        (HomeAssistantError("Camera not found"), "Camera not found"),
        (TimeoutError(), "TimeoutError"),
        (RuntimeError("GET rtsp://admin:hunter 2@cam"), "RuntimeError"),
        (ValueError("admin:hunter2@cam is not valid"), "ValueError"),
    ],
)
def test_an_error_that_quotes_an_address_is_only_named(exception, expected):
    assert describe_error(exception) == expected
