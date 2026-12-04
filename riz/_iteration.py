from collections.abc import Iterator
from dataclasses import dataclass
import re
from typing import override

from .string import String


_LINE_END = re.compile(r"\r\n?|\n")


@dataclass(frozen=True, eq=False, repr=False)
class LineIterator:
    """An opaque traversal of an immutable string."""

    source: String

    @override
    def __str__(self) -> str:
        return "<iterator>"


def iterate_lines(value: LineIterator) -> Iterator[String]:
    text = value.source.value
    start = 0
    for ending in _LINE_END.finditer(text):
        yield String(text[start:ending.start()])
        start = ending.end()
    if start < len(text):
        yield String(text[start:])
