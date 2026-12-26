"""The recordings a home hub asks for over the data stream."""

from typing import TYPE_CHECKING

from homeassistant.util import dt as dt_util

from ...const import LOGGER
from ...datastream.messages import (
    HomeKitSecureVideoDataStreamCloseReason,
    HomeKitSecureVideoDataStreamProtocolName,
    HomeKitSecureVideoDataStreamStatus,
    HomeKitSecureVideoDataStreamTopic,
)
from .constants import DATA_SEND_TARGET_CONTROLLER, DATA_SEND_TYPE_RECORDING
from .recording_session import HomeKitSecureVideoRecordingSession

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from ...datastream import (
        HomeKitSecureVideoDataStreamConnection,
        HomeKitSecureVideoDataStreamServer,
    )
    from ...datastream.messages import HomeKitSecureVideoDataStreamMessage
    from ...ffmpeg import TaskFactory
    from ...models import HomeKitSecureVideoRecordingStatistics
    from ..encoding import HomeKitSecureVideoRecorder


class HomeKitSecureVideoRecordingDeliveries:
    """
    The recordings a home hub asks for over the data stream.

    The hub opens a dataSend stream whenever the linked motion sensor fires, and
    gets one recording at a time.
    """

    def __init__(  # noqa: PLR0913 -- one dependency per collaborator
        self,
        data_stream_server: HomeKitSecureVideoDataStreamServer,
        recorder: HomeKitSecureVideoRecorder,
        *,
        is_allowed: Callable[[], bool],
        is_configured: Callable[[], bool],
        create_task: TaskFactory,
        changed: Callable[[], None],
    ) -> None:
        """Listen to what the hub asks for, and tell when a recording starts or ends."""
        self._recorder = recorder
        self._is_allowed = is_allowed
        self._is_configured = is_configured
        self._create_task = create_task
        self._changed = changed
        self._session: HomeKitSecureVideoRecordingSession | None = None
        self._started = 0
        self._last_statistics: HomeKitSecureVideoRecordingStatistics | None = None
        self._last_recording: datetime | None = None

        for topic, handler in (
            (HomeKitSecureVideoDataStreamTopic.OPEN, self._handle_open),
            (HomeKitSecureVideoDataStreamTopic.ACK, self._handle_acknowledgement),
            (HomeKitSecureVideoDataStreamTopic.CLOSE, self._handle_close),
        ):
            data_stream_server.register_handler(
                HomeKitSecureVideoDataStreamProtocolName.DATA_SEND, topic, handler
            )
        data_stream_server.register_connection_closed_listener(
            self._handle_connection_closed
        )

    @property
    def is_in_flight(self) -> bool:
        """Return whether a recording is being delivered right now."""
        return self._session is not None and not self._session.is_closed

    @property
    def last_recording(self) -> datetime | None:
        """Return when the last recording finished being delivered."""
        return self._last_recording

    @property
    def last_statistics(self) -> HomeKitSecureVideoRecordingStatistics | None:
        """Return how much the last session delivered."""
        return self._last_statistics

    @property
    def started(self) -> int:
        """Return how many recordings were started."""
        return self._started

    def abort(self) -> None:
        """Tear down the recording in flight, which is not allowed any more."""
        if self._session is not None:
            self._session.close(HomeKitSecureVideoDataStreamCloseReason.NOT_ALLOWED)

    async def async_stop(self) -> None:
        """Tear down the recording in flight before the accessory goes away."""
        session = self._session
        if session is not None:
            session.close(HomeKitSecureVideoDataStreamCloseReason.CANCELLED)
            await session.async_stop()

    def _handle_open(
        self,
        connection: HomeKitSecureVideoDataStreamConnection,
        message: HomeKitSecureVideoDataStreamMessage,
    ) -> None:
        """Start delivering a recording, or explain why we cannot."""
        stream_id = message.payload.get("streamId")
        request_id = message.identifier
        rejection = self._rejection_for(message)

        if (
            rejection is not None
            or not isinstance(stream_id, int)
            or request_id is None
        ):
            reason = rejection or HomeKitSecureVideoDataStreamCloseReason.BAD_DATA
            LOGGER.debug("Rejecting a recording request: %s", reason.name)
            if request_id is not None:
                connection.send_response(
                    HomeKitSecureVideoDataStreamProtocolName.DATA_SEND,
                    HomeKitSecureVideoDataStreamTopic.OPEN,
                    request_id,
                    HomeKitSecureVideoDataStreamStatus.PROTOCOL_SPECIFIC_ERROR,
                    {"status": int(reason)},
                )
            return

        LOGGER.debug("Starting recording %s", stream_id)
        self._started += 1
        self._session = HomeKitSecureVideoRecordingSession(
            connection,
            self._recorder,
            stream_id,
            request_id,
            self._create_task,
            self._handle_session_closed,
        )
        self._session.start()
        self._changed()

    def _rejection_for(
        self, message: HomeKitSecureVideoDataStreamMessage
    ) -> HomeKitSecureVideoDataStreamCloseReason | None:
        """Return why a recording request cannot be served, or None."""
        if (
            message.payload.get("target") != DATA_SEND_TARGET_CONTROLLER
            or message.payload.get("type") != DATA_SEND_TYPE_RECORDING
        ):
            return HomeKitSecureVideoDataStreamCloseReason.UNEXPECTED_FAILURE
        if not self._is_allowed():
            return HomeKitSecureVideoDataStreamCloseReason.NOT_ALLOWED
        if self.is_in_flight:
            return HomeKitSecureVideoDataStreamCloseReason.BUSY
        if not self._is_configured() or not self._recorder.is_running:
            return HomeKitSecureVideoDataStreamCloseReason.INVALID_CONFIGURATION
        return None

    def _handle_acknowledgement(
        self,
        connection: HomeKitSecureVideoDataStreamConnection,  # noqa: ARG002 -- handler signature
        message: HomeKitSecureVideoDataStreamMessage,
    ) -> None:
        """Close the session the hub acknowledged."""
        if self._session is not None and self._matches(message):
            self._session.handle_acknowledgement()

    def _handle_close(
        self,
        connection: HomeKitSecureVideoDataStreamConnection,  # noqa: ARG002 -- handler signature
        message: HomeKitSecureVideoDataStreamMessage,
    ) -> None:
        """Close the session the hub asked to close."""
        if self._session is not None and self._matches(message):
            reason = message.payload.get("reason")
            self._session.handle_close(reason if isinstance(reason, int) else None)

    def _handle_connection_closed(
        self, connection: HomeKitSecureVideoDataStreamConnection
    ) -> None:
        """Release the recording whose connection went away."""
        if self._session is not None and self._session.connection is connection:
            self._session.abandon()

    def _matches(self, message: HomeKitSecureVideoDataStreamMessage) -> bool:
        """Return whether the message names the session in flight."""
        return (
            self._session is not None
            and message.payload.get("streamId") == self._session.stream_id
        )

    def _handle_session_closed(self) -> None:
        """Forget the session that just closed, remembering what it delivered."""
        session = self._session
        self._session = None
        if session is not None:
            self._last_statistics = session.statistics
            # A session reaches this from an abort and from its own failure to
            # find an initialization segment as readily as from a delivery, and
            # `last_recording` is the only signal a user has that Secure Video
            # works.
            if session.has_delivered_media:
                self._last_recording = dt_util.utcnow()
        self._changed()
