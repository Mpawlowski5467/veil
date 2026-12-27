"""Read the strings of a JSON text as the text they stand for."""

from __future__ import annotations

import json
import re
from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass

# The closing quote may be missing: tools cut long output short. This also lets
# every string match without a second look, so any text is read in one pass.
_STRING = re.compile(r'"([^"\\\r\n]*(?:\\[^\r\n][^"\\\r\n]*)*)"?')
_ESCAPE = re.compile(
    r"\\(?:u[dD][89abAB][0-9A-Fa-f]{2}\\u[dD][c-fC-F][0-9A-Fa-f]{2}"
    r'|u[0-9A-Fa-f]{4}|["\\/bfnrt])'
)


@dataclass(frozen=True, slots=True)
class DecodedString:
    """The text of one JSON string and where each character came from."""

    text: str
    _after: list[int]  # decoded offsets right after each escape
    _source: list[int]  # their offsets in the source; the string's start first

    def span(self, start: int, end: int) -> tuple[int, int]:
        """Source offsets of ``text[start:end]``."""
        return self._offset(start), self._offset(end)

    def _offset(self, index: int) -> int:
        nearest = bisect_right(self._after, index) - 1
        return self._source[nearest] + index - self._after[nearest]


def decoded_strings(text: str) -> Iterator[DecodedString]:
    """Yield each quoted string of ``text`` that has escapes, decoded.

    ``text`` need not be JSON as a whole, and its last string may be cut short.
    An escape that JSON does not have stays as it is spelled.
    """
    if '"' not in text or "\\" not in text:
        return
    for match in _STRING.finditer(text):
        if "\\" not in match[1]:
            continue
        parts: list[str] = []
        length, cursor = 0, match.start(1)
        after, source = [0], [cursor]
        for escape in _ESCAPE.finditer(text, cursor, match.end(1)):
            decoded = json.loads(f'"{escape[0]}"')
            parts += (text[cursor : escape.start()], decoded)
            length += escape.start() - cursor + len(decoded)
            cursor = escape.end()
            after.append(length)
            source.append(cursor)
        if len(after) > 1:
            parts.append(text[cursor : match.end(1)])
            yield DecodedString("".join(parts), after, source)
