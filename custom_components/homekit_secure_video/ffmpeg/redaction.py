"""Keeps the credentials of the cameras and the keys of the streams out of the log."""

import re
from itertools import takewhile
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Sequence

REDACTED: Final = "***"

# Leaves out the punctuation of the sentence the address is in.
_URL: Final = re.compile(r"\b([a-zA-Z][a-zA-Z0-9+.\-]*://)([^\s'\"]*[^\s'\",;:.)])")
_END_OF_AUTHORITY: Final = re.compile(r"[/?#]")
_SRTP_KEY: Final = re.compile(r"(-srtp_out_params\s+)\S+")


def redact(text: str, secrets: Sequence[str] = ()) -> str:
    """
    Return the text with only the scheme and the host left of every URL.

    A camera takes its credentials in the user info, in the query string or as a
    token in the path. ``secrets`` are the values known to be in the text, which
    no pattern finds reliably: a password may hold any character.
    """
    for secret in sorted(filter(None, secrets), key=len, reverse=True):
        text = _redact_copies(text, secret)
    text = _SRTP_KEY.sub(rf"\1{REDACTED}", text)
    return _URL.sub(lambda url: _redact_url(url[1], url[2]), text)


def describe_error(exception: Exception) -> str:
    """
    Return the text of an error of somebody else, or only its kind.

    An error that quotes an address may quote it cut short, or with a password no
    pattern recognizes, so its text is left out.
    """
    text = str(exception)
    if not text or "://" in text or "@" in text:
        return type(exception).__name__
    return text


def _redact_copies(text: str, secret: str) -> str:
    """Redact every copy of the secret, one of an address cut short included."""
    scheme, separator, rest = secret.partition("://")
    if not separator:
        return text.replace(secret, REDACTED)
    start = scheme + separator
    before, *pieces = text.split(start)
    for piece in pieces:
        copied = sum(
            1
            for _ in takewhile(
                lambda pair: pair[0] == pair[1], zip(piece, rest, strict=False)
            )
        )
        after = piece[copied:]
        if copied == len(rest):
            before += _redact_url(start, rest) + after
        elif copied and not after[:1].isalnum():
            before += start + REDACTED + after
        else:
            # The address of something else, which the pattern takes care of.
            before += start + piece
    return before


def _redact_url(scheme: str, rest: str) -> str:
    """Return the scheme and the host, or no host when it cannot be told apart."""
    authority, *others = _END_OF_AUTHORITY.split(rest, maxsplit=1)
    tail = others[0] if others else ""
    if "@" in tail:
        return f"{scheme}{REDACTED}"
    _, credentials, host = authority.rpartition("@")
    return "".join(
        (
            scheme,
            f"{REDACTED}@" if credentials else "",
            host,
            f"/{REDACTED}" if tail else "",
        )
    )
