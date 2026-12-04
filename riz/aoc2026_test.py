import pytest

import riz

from .check import INT_MAP_TYPE, RizTypeError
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


def test_int_map_updates_preserve_earlier_values():
    runtime = riz.Runtime()
    result = runtime.evaluate(
        "empty = use.aoc2026.int_map()\n"
        + "original = empty.with_entry(-7, 0)\n"
        + "updated = original.with_entry(11, 23).with_entry(-7, 42)\n"
        + "(empty.get(-7), original.get(-7), updated.get(-7), updated.get(11))"
    )
    assert result == riz.Ok(riz.Product((
        riz.Nothing(),
        riz.Some(riz.Integer(0)),
        riz.Some(riz.Integer(42)),
        riz.Some(riz.Integer(23)),
    )))


def test_int_map_can_round_trip_through_the_host_as_a_value():
    runtime = riz.Runtime()
    created = runtime.evaluate("use.aoc2026.int_map().with_entry(12, 30)")
    assert isinstance(created, riz.Ok)
    assert runtime.define("counts", created.value) == riz.Ok(riz.Unit())
    assert runtime.evaluate("counts.get(12)") == riz.Ok(riz.Some(riz.Integer(30)))

    signature = riz.FunctionType(riz.ProductType(()), INT_MAP_TYPE)
    assert runtime.define_function("external", signature, lambda _, _args: created) == (
        riz.Err(RizTypeError())
    )
    interface = riz.ModuleType((("create", signature),))
    assert runtime.register_module("external", interface, lambda _: riz.Ok({})) == (
        riz.Err(RizTypeError())
    )


@pytest.mark.parametrize(
    "source",
    [
        'use.aoc2026.int_map().get("1")',
        'use.aoc2026.int_map().with_entry(1, "2")',
        "for entry in use.aoc2026.int_map().entries(): entry + 1",
    ],
)
def test_int_map_types_are_checked_before_execution(source: str):
    assert riz.Runtime().start(source) == riz.Err(RizTypeError())


def test_riz_counts_frequencies_and_iterates_over_typed_entries():
    runtime = riz.Runtime()
    assert runtime.evaluate(
        "{aoc2026} = use\n"
        + "fn summarize(input):\n"
        + "\tcounts = aoc2026.int_map()\n"
        + "\tinvalid = 0\n"
        + "\tfor line in input.lines():\n"
        + "\t\tmatch aoc2026.parse_integer(line):\n"
        + "\t\t\tOk(id):\n"
        + "\t\t\t\tprevious = match counts.get(id):\n"
        + "\t\t\t\t\tSome(count): count\n"
        + "\t\t\t\t\tNone: 0\n"
        + "\t\t\t\tcounts = counts.with_entry(id, previous + 1)\n"
        + "\t\t\tErr(error): invalid = invalid + 1\n"
        + "\ttotal = 0\n"
        + "\tgroups = 0\n"
        + "\tfor entry in counts.entries():\n"
        + "\t\t(id, count) = entry\n"
        + "\t\ttotal = total + id * count\n"
        + "\t\tgroups = groups + 1\n"
        + "\t(groups, total, invalid)"
    ) == riz.Ok(riz.Unit())
    summarize = runtime.lookup("summarize")
    assert isinstance(summarize, riz.Ok)
    arguments = riz.Product((riz.String("8\r\n-2\r8\nbad\n0\n-2\n"),))
    assert runtime.call(summarize.value, arguments) == (
        riz.Ok(riz.Product((riz.Integer(3), riz.Integer(12), riz.Integer(1))))
    )
