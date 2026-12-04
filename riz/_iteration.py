from collections.abc import Iterator
from dataclasses import dataclass
import re
from typing import override

from ._int_map import IntMap
from .integer import Integer
from .product import Product
from .string import String


_LINE_END = re.compile(r"\r\n?|\n")


@dataclass(frozen=True, eq=False, repr=False)
class IteratorValue:
    """An opaque traversal of immutable data."""

    source: String | IntMap

    @override
    def __str__(self) -> str:
        return "<iterator>"


def iterate(value: IteratorValue) -> Iterator[String | Product[Integer]]:
    source = value.source
    if isinstance(source, IntMap):
        for entry in source.items:
            yield Product(entry)
        return

    text = source.value
    start = 0
    for ending in _LINE_END.finditer(text):
        yield String(text[start:ending.start()])
        start = ending.end()
    if start < len(text):
        yield String(text[start:])
