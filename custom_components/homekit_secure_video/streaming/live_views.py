"""The live views of one camera."""

import asyncio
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
        self._openings: dict[str, asyncio.Task[None]] = {}
        self._stopped = False

    @property
    def is_any_running(self) -> bool:
        """Return whether somebody is watching."""
        return any(view.is_running for view in self._views.values())

    async def async_open(
        self,
        session: HomeKitSecureVideoStreamSessionInfo,
        request: HomeKitSecureVideoStreamRequest,
    ) -> bool:
        """
        Show the camera to a controller, and return whether it worked.

        A view called off while it opened counts as opened: whoever called it off
        is waiting for this answer to free the slot.
        """
        session_id = str(session["id"])
        # Another start of the session may have come first while this one waited.
        while session_id in self._openings or session_id in self._views:
            await self.async_close(session)
        if self._stopped:
            return False
        opening = self._create_task(
            self._async_open_view(session_id, session["stream_idx"], request),
            "live view opening",
        )
        self._openings[session_id] = opening
        try:
            await asyncio.wait({opening})
        except asyncio.CancelledError:
            opening.cancel()
            raise
        finally:
            del self._openings[session_id]
        return opening.cancelled() or session_id in self._views

    async def async_close(self, session: HomeKitSecureVideoStreamSessionInfo) -> None:
        """Stop showing the camera to a controller, even if it did not start yet."""
        session_id = str(session["id"])
        await self._async_call_off(session_id)
        view = self._views.pop(session_id, None)
        if view is not None:
            await view.async_stop()
            self._changed()

    async def async_stop(self) -> None:
        """End every view at once, and refuse new ones."""
        self._stopped = True
        await asyncio.gather(*map(self._async_call_off, tuple(self._openings)))
        views = tuple(self._views.values())
        self._views.clear()
        await asyncio.gather(*(view.async_stop() for view in views))

    async def _async_call_off(self, session_id: str) -> None:
        """
        Stop opening a view, and wait until the controller got its answer.

        HAP-python takes the slot when ``async_open`` returns. Freed before that, it
        would be taken for good. ``async_open`` waits for the task since it created
        it, so it returns first; another start may then have come before this one.
        """
        while (opening := self._openings.get(session_id)) is not None:
            opening.cancel()
            await asyncio.wait({opening})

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
