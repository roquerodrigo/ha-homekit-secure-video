"""Cuts a recording segment into the events that carry it."""

from typing import TYPE_CHECKING

from .constants import (
    MAX_CHUNK_SIZE,
    PACKET_TYPE_MEDIA_FRAGMENT,
    PACKET_TYPE_MEDIA_INITIALIZATION,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ...datastream.opack import OpackValue


def segment_events(
    payload: bytes,
    *,
    stream_id: int,
    sequence_number: int,
    is_initialization: bool,
    is_last: bool,
) -> Iterator[dict[str, OpackValue]]:
    """Yield one event for each chunk of the size the hub accepts."""
    offsets = range(0, len(payload), MAX_CHUNK_SIZE) or (0,)
    for index, offset in enumerate(offsets, start=1):
        is_last_chunk = index == len(offsets)
        metadata: dict[str, OpackValue] = {
            "dataType": (
                PACKET_TYPE_MEDIA_INITIALIZATION
                if is_initialization
                else PACKET_TYPE_MEDIA_FRAGMENT
            ),
            "dataSequenceNumber": sequence_number,
            "dataChunkSequenceNumber": index,
            "isLastDataChunk": is_last_chunk,
        }
        if index == 1:
            metadata["dataTotalSize"] = len(payload)

        chunk = payload[offset : offset + MAX_CHUNK_SIZE]
        event: dict[str, OpackValue] = {
            "streamId": stream_id,
            "packets": [{"data": chunk, "metadata": metadata}],
        }
        if is_last_chunk and is_last:
            event["endOfStream"] = True
        yield event
