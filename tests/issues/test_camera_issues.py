import json
from pathlib import Path

import pytest
from homeassistant.helpers import issue_registry

from custom_components.homekit_secure_video.const import DOMAIN
from custom_components.homekit_secure_video.issues import (
    async_clear_issues,
    async_review_camera_source,
    async_review_recorder_health,
)
from custom_components.homekit_secure_video.issues.camera_issues import (
    NO_STREAM_SOURCE,
    OVERSIZED_SOURCE,
    RECORDER_UNAVAILABLE,
    UNSUPPORTED_CODEC,
)
from custom_components.homekit_secure_video.models import (
    HomeKitSecureVideoSourceProfile,
)


def _profile(**overrides):
    return HomeKitSecureVideoSourceProfile(**overrides)


def _issue(hass, config_entry, issue):
    return issue_registry.async_get(hass).async_get_issue(
        DOMAIN, f"{config_entry.entry_id}_{issue}"
    )


def test_a_camera_without_a_stream_source_raises_an_issue(hass, config_entry):
    async_review_camera_source(hass, config_entry, _profile(), has_stream_source=False)

    assert _issue(hass, config_entry, NO_STREAM_SOURCE) is not None


def test_a_healthy_camera_raises_nothing(hass, config_entry):
    async_review_camera_source(
        hass,
        config_entry,
        _profile(video_codec="h264", width=1920, height=1080),
        has_stream_source=True,
    )

    assert _issue(hass, config_entry, NO_STREAM_SOURCE) is None
    assert _issue(hass, config_entry, UNSUPPORTED_CODEC) is None
    assert _issue(hass, config_entry, OVERSIZED_SOURCE) is None


def test_an_unsupported_codec_raises_an_issue_while_copying(hass, config_entry):
    hass.config_entries.async_update_entry(config_entry, options={"reencode": False})

    async_review_camera_source(
        hass, config_entry, _profile(video_codec="hevc"), has_stream_source=True
    )

    raised = _issue(hass, config_entry, UNSUPPORTED_CODEC)
    assert raised is not None
    assert raised.translation_placeholders["codec"] == "hevc"


def test_an_unsupported_codec_is_not_an_issue_while_re_encoding(hass, config_entry):
    hass.config_entries.async_update_entry(config_entry, options={"reencode": True})

    async_review_camera_source(
        hass, config_entry, _profile(video_codec="hevc"), has_stream_source=True
    )

    assert _issue(hass, config_entry, UNSUPPORTED_CODEC) is None


def test_an_oversized_source_raises_an_issue_only_while_copying(hass, config_entry):
    hass.config_entries.async_update_entry(config_entry, options={"reencode": False})

    async_review_camera_source(
        hass,
        config_entry,
        _profile(video_codec="h264", width=2880, height=1616),
        has_stream_source=True,
    )

    raised = _issue(hass, config_entry, OVERSIZED_SOURCE)
    assert raised is not None
    assert raised.translation_placeholders["source_resolution"] == "2880x1616"


def test_an_oversized_source_is_not_an_issue_while_re_encoding(hass, config_entry):
    hass.config_entries.async_update_entry(config_entry, options={"reencode": True})

    async_review_camera_source(
        hass,
        config_entry,
        _profile(video_codec="h264", width=2880, height=1616),
        has_stream_source=True,
    )

    assert _issue(hass, config_entry, OVERSIZED_SOURCE) is None


def test_a_resolved_problem_withdraws_its_issue(hass, config_entry):
    hass.config_entries.async_update_entry(config_entry, options={"reencode": False})

    async_review_camera_source(
        hass, config_entry, _profile(video_codec="hevc"), has_stream_source=True
    )
    async_review_camera_source(
        hass, config_entry, _profile(video_codec="h264"), has_stream_source=True
    )

    assert _issue(hass, config_entry, UNSUPPORTED_CODEC) is None


def test_removing_an_entry_withdraws_every_issue(hass, config_entry):
    hass.config_entries.async_update_entry(config_entry, options={"reencode": False})

    async_review_camera_source(
        hass, config_entry, _profile(video_codec="hevc"), has_stream_source=False
    )

    async_clear_issues(hass, config_entry.entry_id)

    assert _issue(hass, config_entry, NO_STREAM_SOURCE) is None
    assert _issue(hass, config_entry, UNSUPPORTED_CODEC) is None


def test_a_recorder_that_cannot_stay_up_raises_an_issue(hass, config_entry):
    async_review_recorder_health(hass, config_entry, failing=True)

    assert _issue(hass, config_entry, RECORDER_UNAVAILABLE) is not None


def test_a_recovered_recorder_withdraws_its_issue(hass, config_entry):
    async_review_recorder_health(hass, config_entry, failing=True)
    async_review_recorder_health(hass, config_entry, failing=False)

    assert _issue(hass, config_entry, RECORDER_UNAVAILABLE) is None


def test_removing_an_entry_withdraws_the_recorder_issue(hass, config_entry):
    async_review_recorder_health(hass, config_entry, failing=True)

    async_clear_issues(hass, config_entry.entry_id)

    assert _issue(hass, config_entry, RECORDER_UNAVAILABLE) is None


@pytest.mark.parametrize(
    "issue",
    [
        NO_STREAM_SOURCE,
        UNSUPPORTED_CODEC,
        OVERSIZED_SOURCE,
        RECORDER_UNAVAILABLE,
    ],
)
def test_every_issue_is_translated(issue):
    translations = json.loads(
        (
            Path(__file__).parent.parent.parent
            / "custom_components"
            / "homekit_secure_video"
            / "translations"
            / "en.json"
        ).read_text(encoding="utf-8")
    )
    assert issue in translations["issues"]


def test_an_oversized_source_is_measured_against_the_capped_offer(hass, config_entry):
    hass.config_entries.async_update_entry(
        config_entry,
        options={"reencode": False, "max_width": 1280, "max_height": 720},
    )

    async_review_camera_source(
        hass,
        config_entry,
        _profile(video_codec="h264", width=1920, height=1080),
        has_stream_source=True,
    )

    raised = _issue(hass, config_entry, OVERSIZED_SOURCE)
    assert raised is not None
    assert raised.translation_placeholders["offered_resolution"] == "1280x720"


def test_an_oversized_square_source_is_measured_against_the_square_offer(
    hass, config_entry
):
    hass.config_entries.async_update_entry(config_entry, options={"reencode": False})

    async_review_camera_source(
        hass,
        config_entry,
        _profile(video_codec="h264", width=1536, height=1536),
        has_stream_source=True,
    )

    raised = _issue(hass, config_entry, OVERSIZED_SOURCE)
    assert raised is not None
    assert raised.translation_placeholders["offered_resolution"] == "1080x1080"


def test_every_issue_belongs_to_its_entry_and_offers_no_fix(hass, config_entry):
    async_review_camera_source(hass, config_entry, _profile(), has_stream_source=False)

    raised = _issue(hass, config_entry, NO_STREAM_SOURCE)
    assert raised.issue_id.startswith(config_entry.entry_id)
    assert not raised.is_fixable
    assert raised.translation_placeholders == {
        "entry": "Front Door",
        "camera": "camera.front_door",
    }
