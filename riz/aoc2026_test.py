import pytest

import riz

from .check import RizTypeError
from .repl import render


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0", 0),
        ("+0042", 42),
        ("-42", -42),
        ("٤٢", 42),
        ("", None),
        ("-", None),
        (" 42", None),
        ("42\n", None),
        ("4_2", None),
        ("²", None),
    ],
)
def test_builtin_parse_integer(text: str, expected: int | None):
    runtime = riz.Runtime()
    assert runtime.define("text", riz.String(text)) == riz.Ok(riz.Unit())
    result = runtime.evaluate("use.aoc2026.parse_integer(text)")
    if expected is None:
        assert result == riz.Ok(riz.Failure(riz.String("expected a decimal integer")))
    else:
        assert result == riz.Ok(riz.Success(riz.Integer(expected)))


def test_builtin_parse_integer_round_trips_beyond_pythons_decimal_digit_limit():
    runtime = riz.Runtime()
    text = "-1" + "0" * 4_999 + "7"
    assert runtime.define("text", riz.String(text)) == riz.Ok(riz.Unit())
    source = "use.aoc2026.parse_integer(text)"
    assert runtime.evaluate(source) == riz.Ok(riz.Success(riz.Integer(-(10 ** 5_000 + 7))))
    assert render(source, runtime) == f"Ok({text})"


def test_builtin_parse_integer_requires_a_string():
    assert riz.Runtime().start("use.aoc2026.parse_integer(42)") == riz.Err(RizTypeError())


def test_riz_walks_and_parses_integer_lines():
    runtime = riz.Runtime()
    assert runtime.define("input", riz.String("33\r\nbad\r-2\n+11")) == riz.Ok(riz.Unit())
    assert runtime.evaluate(
        "{aoc2026} = use\n"
        + "sum = 0\n"
        + "invalid = 0\n"
        + "for line in input.lines():\n"
        + "\tmatch aoc2026.parse_integer(line):\n"
        + "\t\tOk(value): sum = sum + value\n"
        + "\t\tErr(error): invalid = invalid + 1\n"
        + "(sum, invalid)"
    ) == riz.Ok(riz.Product((riz.Integer(42), riz.Integer(1))))
