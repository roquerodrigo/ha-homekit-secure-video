from custom_components.homekit_secure_video.recording.configuration import (
    HomeKitSecureVideoRecordingAudioCodec,
    parse_selected_configuration,
)
from custom_components.homekit_secure_video.recording.encoding.recording_command import (  # noqa: E501
    HomeKitSecureVideoRecordingCommand,
)

from ...builders import selected_tlv

CONFIGURATION = parse_selected_configuration(selected_tlv())


def test_recording_command_encodes_video_and_audio():
    command = HomeKitSecureVideoRecordingCommand(
        input_source="rtsp://camera/stream",
        configuration=CONFIGURATION,
        source_has_audio=True,
    )
    arguments = command.arguments

    assert arguments[arguments.index("-c:v") + 1] == "libx264"
    assert arguments[arguments.index("-profile:v") + 1] == "high"
    assert arguments[arguments.index("-level:v") + 1] == "4.0"
    assert arguments[arguments.index("-c:a") + 1] == "aac"
    assert arguments[arguments.index("-map") + 1] == "0:v:0"
    assert "0:a:0" in arguments
    assert arguments[-1] == "pipe:1"


def test_recording_command_forces_keyframes_at_the_fragment_length():
    command = HomeKitSecureVideoRecordingCommand(
        input_source="rtsp://camera/stream",
        configuration=CONFIGURATION,
        source_has_audio=False,
    )
    arguments = command.arguments

    assert arguments[arguments.index("-g") + 1] == "120"
    assert (
        arguments[arguments.index("-force_key_frames") + 1] == "expr:gte(t,n_forced*4)"
    )


def test_recording_command_scales_to_the_negotiated_size():
    command = HomeKitSecureVideoRecordingCommand(
        input_source="rtsp://camera/stream",
        configuration=CONFIGURATION,
        source_has_audio=False,
    )

    assert (
        "scale=w=1920:h=1080" in command.arguments[command.arguments.index("-vf") + 1]
    )


def test_recording_command_generates_silence_without_source_audio():
    command = HomeKitSecureVideoRecordingCommand(
        input_source="rtsp://camera/stream",
        configuration=CONFIGURATION,
        source_has_audio=False,
    )
    arguments = command.arguments

    assert "anullsrc=channel_layout=mono:sample_rate=16000" in arguments
    assert "1:a:0" in arguments


def test_recording_command_fragments_on_keyframes():
    command = HomeKitSecureVideoRecordingCommand(
        input_source="rtsp://camera/stream",
        configuration=CONFIGURATION,
        source_has_audio=False,
    )
    arguments = command.arguments

    assert (
        arguments[arguments.index("-movflags") + 1]
        == "frag_keyframe+empty_moov+default_base_moof"
    )
    assert arguments[arguments.index("-frag_duration") + 1] == "4000000"


def test_recording_command_never_asks_for_aac_eld():
    """The native aac encoder refuses aac_eld; every recorder start would die."""
    configuration = parse_selected_configuration(
        selected_tlv(audio_codec=int(HomeKitSecureVideoRecordingAudioCodec.AAC_ELD))
    )
    command = HomeKitSecureVideoRecordingCommand(
        input_source="rtsp://camera",
        configuration=configuration,
        source_has_audio=True,
    )

    assert command.arguments[command.arguments.index("-profile:a") + 1] == "aac_low"


def test_recording_can_copy_the_camera_stream():
    command = HomeKitSecureVideoRecordingCommand(
        input_source="rtsp://camera/stream",
        configuration=CONFIGURATION,
        source_has_audio=False,
        reencode=False,
    )
    arguments = command.arguments

    assert arguments[arguments.index("-c:v") + 1] == "copy"
    assert "libx264" not in arguments
    # Audio is still encoded: HomeKit will not play a recording without AAC.
    assert arguments[arguments.index("-c:a") + 1] == "aac"


def test_recording_while_copying_corrects_an_over_spec_level():
    command = HomeKitSecureVideoRecordingCommand(
        input_source="rtsp://camera/stream",
        configuration=CONFIGURATION,
        source_has_audio=False,
        reencode=False,
        source_level=51,
    )

    assert "h264_metadata=level=4" in command.arguments
