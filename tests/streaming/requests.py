"""What HAP-python hands over when a controller asks for a live view."""

STREAM_REQUEST = {
    "address": "192.168.1.10",
    "v_port": 50000,
    "v_srtp_key": "c3JydHBrZXk=",
    "v_ssrc": 12345,
    "v_max_bitrate": 299,
}
AUDIO_REQUEST = {
    **STREAM_REQUEST,
    "a_port": 50002,
    "a_srtp_key": "YXVkaW9rZXk=",
    "a_ssrc": 54321,
    "a_codec": b"\x03",
    "a_channel": 1,
    "a_sample_rate": 24,
    "a_packet_time": 20,
    "a_max_bitrate": 32,
    "a_payload_type": b"n",
}
