"""The live views of one camera."""

from typing import TYPE_CHECKING

from ..const import LOGGER
from .command import HomeKitSecureVideoLiveStreamCommand
from .live_view import HomeKitSecureVideoLiveView

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..ffmpeg import TaskFactory
    from ..source import HomeKitSecureVideoCameraSource
    from .stream_request import HomeKitSecureVideoStreamRequest
    from .stream_session_info import HomeKitSecureVideoStreamSessionInfo


class HomeKitSecureVideoLiveViews:
    """The live views of one camera, one ffmpeg process each."""

    def __init__(  # noqa: PLR0913 -- one dependency per collaborator
        self,
        source: HomeKitSecureVideoCameraSource,
        *,
        reencode: bool,
        with_audio: bool,
        create_task: TaskFactory,
        changed: Callable[[], None],
        slot_freed: Callable[[int], None],
    ) -> None:
        """Take the camera to show, and who to tell about what happens to it."""
        self._source = source
        self._reencode = reencode
        self._with_audio = with_audio
        self._create_task = create_task
        self._changed = changed
        self._slot_freed = slot_freed
        self._views: dict[str, HomeKitSecureVideoLiveView] = {}

    @property
    def is_any_running(self) -> bool:
        """Return whether somebody is watching."""
        return any(view.is_running for view in self._views.values())

    async def async_open(
        self,
        session: HomeKitSecureVideoStreamSessionInfo,
        request: HomeKitSecureVideoStreamRequest,
    ) -> bool:
        """Show the camera to a controller, and return whether it worked."""
        session_id = str(session["id"])
        await self._async_open_view(session_id, session["stream_idx"], request)
        return session_id in self._views

    async def async_close(self, session: HomeKitSecureVideoStreamSessionInfo) -> None:
        """Stop showing the camera to a controller."""
        session_id = str(session["id"])
        view = self._views.pop(session_id, None)
        if view is not None:
            await view.async_stop()
            self._changed()

    async def async_stop(self) -> None:
        """End every view at once."""
        views = tuple(self._views.values())
        self._views.clear()
        for view in views:
            await view.async_stop()

    async def _async_open_view(
        self,
        session_id: str,
        stream_index: int,
        request: HomeKitSecureVideoStreamRequest,
    ) -> None:
        """Start ffmpeg and keep the view, unless one of the two is not available."""
        address = await self._source.async_usable_address()
        if address is None:
            return
        profile = self._source.profile

        def handle_ended(ended: HomeKitSecureVideoLiveView) -> None:
            """Free the slot of a view whose ffmpeg left on its own."""
            if self._views.get(session_id) is not ended:
                return
            del self._views[session_id]
            LOGGER.debug("Live stream session %s ended on its own", session_id)
            self._slot_freed(stream_index)
            self._changed()

        view = HomeKitSecureVideoLiveView(
            self._source.ffmpeg_binary,
            HomeKitSecureVideoLiveStreamCommand(
                input_source=address,
                request=request,
                reencode=self._reencode,
                source_level=profile.video_level,
                source_has_audio=self._with_audio and profile.has_audio,
            ),
            self._create_task,
            handle_ended,
        )
        if await view.async_start():
            self._views[session_id] = view
            self._changed()
