"""What a child process writes to its error pipe."""

from typing import TYPE_CHECKING

from .redaction import redact

if TYPE_CHECKING:
    import asyncio
    from collections.abc import AsyncIterator, Sequence


async def read_error_lines(
    process: asyncio.subprocess.Process, secrets: Sequence[str] | None = None
) -> AsyncIterator[str]:
    """
    Yield every line until the process closes the pipe.

    The pipe has to be read even when nobody wants the lines: a source that warns
    on every frame fills it in minutes, and the process then blocks for good while
    it still counts as running.
    """
    if process.stderr is None:
        return
    while True:
        try:
            line = await process.stderr.readline()
        except ValueError:
            # Longer than the buffer of the pipe, which was emptied.
            continue
        if not line:
            return
        text = line.decode(errors="replace").strip()
        if text:
            yield text if secrets is None else redact(text, secrets)
