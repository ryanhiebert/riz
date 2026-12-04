import pytest

import riz

from .check import IteratorType, RizNameError, RizTypeError
from .parse import RizParseError


@pytest.mark.parametrize(
    ("text", "lines"),
    [
        ("", []),
        ("\n", [""]),
        ("a", ["a"]),
        ("a\r", ["a"]),
        ("a\n\n", ["a", ""]),
        ("a\r\nb\rc\nd", ["a", "b", "c", "d"]),
        ("café\r\n\r\n世界\n", ["café", "", "世界"]),
        ("a\u2028b", ["a\u2028b"]),
    ],
)
def test_for_over_lines_resumes_through_every_item(text: str, lines: list[str]):
    runtime = riz.Runtime()
    assert runtime.define("input", riz.String(text)) == riz.Ok(riz.Unit())
    started = runtime.start('for line in input.lines():\n\tprint(line)')
    assert isinstance(started, riz.Ok)

    computation = started.value
    for line in lines:
        assert computation.advance() == riz.Suspended(riz.OutputRequest(line + "\n"))
        assert computation.resume(riz.Ok(riz.Unit())) == riz.Yielded()
    assert computation.advance() == riz.Finished(riz.Ok(riz.Unit()))


def test_host_calls_a_riz_line_counter_with_definition_site_inference():
    runtime = riz.Runtime()
    assert runtime.evaluate(
        "fn count_lines(input):\n"
        + "\tcount = 0\n"
        + "\tfor line in input.lines():\n"
        + '\t\tcount = count + if line == "": 0 else: 1\n'
        + "\tcount"
    ) == riz.Ok(riz.Unit())
    counter = runtime.lookup("count_lines")
    assert isinstance(counter, riz.Ok)
    assert runtime.call(counter.value, riz.Product((riz.String("a\r\nb\n\nc"),))) == (
        riz.Ok(riz.Integer(3))
    )
    assert runtime.call(counter.value, riz.Product((riz.Integer(42),))) == (
        riz.Err(RizTypeError())
    )


def test_iterator_values_round_trip_through_the_host_without_native_iteration():
    runtime = riz.Runtime()
    assert runtime.evaluate(
        "fn lines(input): input.lines()\n"
        + "fn count(items):\n"
        + "\tcount = 0\n"
        + "\tfor line in items: count = count + 1\n"
        + "\tcount"
    ) == riz.Ok(riz.Unit())
    maker, counter = runtime.lookup("lines"), runtime.lookup("count")
    assert isinstance(maker, riz.Ok) and isinstance(counter, riz.Ok)
    iterator = runtime.call(maker.value, riz.Product((riz.String("a\nb"),)))
    assert isinstance(iterator, riz.Ok)
    assert runtime.define("items", iterator.value) == riz.Ok(riz.Unit())
    assert runtime.evaluate("count(items)") == riz.Ok(riz.Integer(2))
    assert runtime.call(counter.value, riz.Product((iterator.value,))) == (
        riz.Ok(riz.Integer(2))
    )
    assert runtime.evaluate("items.next()") == riz.Err(RizTypeError())

    iterator_type = IteratorType(riz.Type.STRING)
    for signature in (
        riz.FunctionType(riz.ProductType((iterator_type,)), riz.Type.INTEGER),
        riz.FunctionType(riz.ProductType(()), riz.OptionType(iterator_type)),
    ):
        rejected = runtime.define_function("native", signature, lambda _, _arguments: iterator)
        assert rejected == riz.Err(RizTypeError())


def test_for_evaluates_its_source_once_and_preserves_outer_bindings():
    runtime = riz.Runtime()
    calls = 0

    def get_input(runtime: riz.Runtime, arguments: riz.Product[riz.Value]) -> riz.Result[riz.Value]:
        nonlocal calls
        del runtime, arguments
        calls += 1
        return riz.Ok(riz.String("a\nb"))

    signature = riz.FunctionType(riz.ProductType(()), riz.Type.STRING)
    assert runtime.define_function("get_input", signature, get_input) == riz.Ok(riz.Unit())
    assert runtime.evaluate(
        "line = 42\n"
        + "count = 0\n"
        + "for line in get_input().lines():\n"
        + "\tlocal = line\n"
        + "\tcount = count + 1\n"
        + "(line, count)"
    ) == riz.Ok(riz.Product((riz.Integer(42), riz.Integer(2))))
    assert calls == 1
    assert runtime.lookup("local") == riz.Err(RizNameError())


@pytest.mark.parametrize(
    "source",
    [
        'for item in "text": ()',
        'for item in "text".lines: ()',
        'for item in "text".lines(): item + 1',
        'value = 1\nfor item in "".lines(): value = 1 / 2\nvalue.numerator',
    ],
)
def test_for_rejects_invalid_types_during_checking(source: str):
    assert riz.Runtime().start(source) == riz.Err(RizTypeError())


@pytest.mark.parametrize(
    "source",
    [
        'for item "text".lines(): ()',
        'for item in "text".lines() ()',
        'for item in "text".lines():',
        'for True in "text".lines(): ()',
    ],
)
def test_for_rejects_invalid_syntax(source: str):
    assert riz.Runtime().start(source) == riz.Err(RizParseError())
