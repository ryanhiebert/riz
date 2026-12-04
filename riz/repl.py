"""A thin read-eval-print loop over the Riz runtime.

Each entry is parsed and evaluated as its own complete program, and its value is
printed. A block is submitted with a blank line. A parenthesized expression can
continue until its closing parenthesis.

Run it with `python -m riz` (or `python -m riz.repl`).
"""

from collections.abc import Callable
import sys

from ._console import evaluate
from .lex import ColonToken, LeftParenthesisToken, RightParenthesisToken, lex
from .result import Err, Ok
from .runtime import Runtime
from .unit import Unit

# Same width, so the continuation lines up under the prompt.
_PROMPT = "riz> "
_CONTINUATION = "...| "


def render(source: str, runtime: Runtime) -> str | None:
    """Render one line of input: the value, or a friendly error.

    Returns `None` when there's nothing to echo — blank input, or a binding
    (which evaluates to `Unit`).
    """
    if not source.strip():
        return None
    match evaluate(source, runtime):
        case Ok(Unit()):
            return None
        case Ok(value):
            return str(value)
        case Err(error):
            # Errors are fieldless; the type name is the whole story.
            return f"error: {type(error).__name__}"


def continuation_indent(source: str) -> str | None:
    """Return the tabs to insert after Enter, or None to submit the entry."""
    depth = 0
    in_block = False
    logical_indent = ""
    next_indent = ""
    lines = source.split("\n")
    for line in lines:
        if not line.strip():
            continue
        body = line.lstrip("\t")
        indent = line[:len(line) - len(body)]
        previous_depth = depth
        if previous_depth == 0:
            logical_indent = indent
        tokens = lex(body.lstrip(" "))
        for token in tokens:
            if isinstance(token, LeftParenthesisToken):
                depth += 1
            elif isinstance(token, RightParenthesisToken):
                depth = max(0, depth - 1)
        if depth:
            next_indent = indent + "\t" if depth > previous_depth else indent
        elif tokens and isinstance(tokens[-1], ColonToken):
            in_block = True
            next_indent = logical_indent + "\t"
        else:
            next_indent = logical_indent
    if depth or (in_block and lines[-1].strip()):
        return next_indent
    return None


def _entry_reader() -> Callable[[], str]:
    def read_line(prompt: str, indent: str) -> str:
        del indent
        return input(prompt)

    if sys.stdin.isatty() and sys.stdout.isatty():
        try:
            import readline
        except ImportError:  # pragma: no cover
            pass
        else:
            if readline.backend == "editline":
                try:
                    from ._repl_editor import make_reader

                    return make_reader(_PROMPT, _CONTINUATION, continuation_indent)
                except (ImportError, OSError, RuntimeError, AttributeError):
                    # Some CPython builds or terminals cannot use this editor.
                    readline.parse_and_bind("bind ^I ed-insert")
            else:
                readline.parse_and_bind("tab: self-insert")

                def read_with_prefill(prompt: str, indent: str) -> str:
                    readline.set_startup_hook(lambda: readline.insert_text(indent))
                    try:
                        return input(prompt)
                    finally:
                        readline.set_startup_hook(None)

                read_line = read_with_prefill

    def read_entry() -> str:
        source = read_line(_PROMPT, "")
        while (indent := continuation_indent(source)) is not None:
            try:
                source += "\n" + read_line(_CONTINUATION, indent)
            except EOFError:
                print()
                break
        return source

    return read_entry


def repl() -> None:
    """Read an entry, evaluate it, print the result; repeat until EOF."""
    read_entry = _entry_reader()
    runtime = Runtime()
    while True:
        try:
            source = read_entry()
        except EOFError:  # Ctrl-D: leave the REPL.
            print()
            return
        except KeyboardInterrupt:  # Ctrl-C: abandon this line, keep going.
            print()
            continue
        if source == "exit":  # a bare `exit` at the top level leaves the REPL
            return
        rendered = render(source, runtime)
        if rendered is not None:
            print(rendered)


def test_render_value():
    runtime = Runtime()
    assert render("6/4", runtime) == "3/2"
    assert render("2 + 3", runtime) == "5"
    assert render("True", runtime) == "True"
    assert render('"name"', runtime) == '"name"'


def test_render_blank_is_silent():
    runtime = Runtime()
    assert render("", runtime) is None
    assert render("   ", runtime) is None  # whitespace-only counts as blank
    assert render("()", runtime) is None  # the empty product is Unit


def test_render_error():
    runtime = Runtime()
    assert render("1/0", runtime) == "error: RizDivisionByZeroError"
    assert render("1+", runtime) == "error: RizParseError"
    assert render("True+1", runtime) == "error: RizTypeError"
    assert render("nope", runtime) == "error: RizNameError"


def test_render_binding_is_silent_then_usable():
    runtime = Runtime()
    assert render("x = 6/4", runtime) is None  # a binding echoes nothing
    assert render("x + x", runtime) == "3"  # ...but the name carries across calls


def test_continuation_indent():
    assert continuation_indent("fn f():") == "\t"
    assert continuation_indent("fn f():\n\twhile True:") == "\t\t"
    assert continuation_indent('fn f():\n\tprint(":(")') == "\t"
    assert continuation_indent("fn f():\n\t42\n\t") is None
    assert continuation_indent("if True: 1 else: 0") is None
    assert continuation_indent('":("') is None


def test_parenthesis_continuation_indent():
    assert continuation_indent("(1 +") == "\t"
    assert continuation_indent("(1 +\n") == "\t"
    assert continuation_indent("(1 +\n\t2)") is None
    assert continuation_indent("fn f(\n\tn\n\t):") == "\t"
    assert continuation_indent("fn f():\n\t(1 +\n\t\t2)") == "\t"


def test_render_a_multi_line_block():
    runtime = Runtime()
    # What a completed multi-line REPL entry becomes: one newline-joined source.
    source = "i = 1\nsum = 0\nwhile i <= 5:\n\tsum = sum + i\n\ti = i + 1\nsum"
    assert render(source, runtime) == "15"


if __name__ == "__main__":
    repl()
