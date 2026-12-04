"""Temporary built-in operations for experimenting during Advent of Code 2026."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from ._int_map import IntMap
from .check import FunctionType, INT_MAP_TYPE, ModuleType, ProductType, ResultType, Type
from .eval import NativeFunction, Suspend, Value
from .integer import Integer
from .product import Product
from .result import Ok, Result
from .string import String
from .variant import Failure, Success


_PARSE_INTEGER = FunctionType(
    ProductType((Type.STRING,)), ResultType(Type.INTEGER, Type.STRING)
)
_INT_MAP = FunctionType(ProductType(()), INT_MAP_TYPE)
_READ_FILE = FunctionType(
    ProductType((Type.STRING,)), ResultType(Type.STRING, Type.STRING)
)
_FORMAT_INTEGER = FunctionType(ProductType((Type.INTEGER,)), Type.STRING)
INTERFACE = ModuleType((
    ("parse_integer", _PARSE_INTEGER),
    ("int_map", _INT_MAP),
    ("read_file", _READ_FILE),
    ("format_integer", _FORMAT_INTEGER),
))


@dataclass(frozen=True)
class ReadFileRequest:
    path: str


def load() -> Result[Mapping[str, Value]]:
    return Ok({
        "parse_integer": NativeFunction("aoc2026.parse_integer", _PARSE_INTEGER, _parse_integer),
        "int_map": NativeFunction("aoc2026.int_map", _INT_MAP, _int_map),
        "read_file": NativeFunction("aoc2026.read_file", _READ_FILE, _read_file),
        "format_integer": NativeFunction(
            "aoc2026.format_integer", _FORMAT_INTEGER, _format_integer
        ),
    })


def _int_map(arguments: Product[Value]) -> Result[Value]:
    assert not arguments.items
    return Ok(IntMap())


def _read_file(arguments: Product[Value]) -> Suspend:
    (path,) = arguments.items
    assert isinstance(path, String)
    return Suspend(ReadFileRequest(path.value))


def _format_integer(arguments: Product[Value]) -> Result[Value]:
    (value,) = arguments.items
    assert isinstance(value, Integer)
    return Ok(String(str(value)))


def _parse_integer(arguments: Product[Value]) -> Result[Value]:
    (source,) = arguments.items
    assert isinstance(source, String)
    text = source.value
    digits = text[1:] if text.startswith(("+", "-")) else text
    if not digits.isdecimal():
        return Ok(Failure(String("expected a decimal integer")))

    # Parse short chunks to keep exact integers independent of Python's digit limit.
    chunk_size = 256
    value = 0
    for start in range(0, len(digits), chunk_size):
        chunk = digits[start : start + chunk_size]
        scale = cast(int, 10 ** len(chunk))
        value = value * scale + int(chunk)
    return Ok(Success(Integer(-value if text.startswith("-") else value)))
