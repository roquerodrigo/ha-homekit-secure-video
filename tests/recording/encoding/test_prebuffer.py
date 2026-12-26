from custom_components.homekit_secure_video.recording.encoding.prebuffer import (
    HomeKitSecureVideoPrebuffer,
)


def test_prebuffer_sizes_itself_from_the_negotiated_length():
    prebuffer = HomeKitSecureVideoPrebuffer(8000, 4000)

    assert prebuffer.capacity == 5


def test_prebuffer_drops_the_oldest_fragment_when_full():
    prebuffer = HomeKitSecureVideoPrebuffer(4000, 4000)
    for index in range(10):
        prebuffer.append(bytes([index]))

    assert len(prebuffer.fragments) == prebuffer.capacity
    assert prebuffer.fragments[-1] == b"\x09"


def test_prebuffer_clears():
    prebuffer = HomeKitSecureVideoPrebuffer(4000, 4000)
    prebuffer.append(b"x")
    prebuffer.clear()

    assert prebuffer.fragments == ()
