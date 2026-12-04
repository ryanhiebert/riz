"""Adapt CPython's terminal editor for the libedit console."""

from collections.abc import Callable
import sys
from typing import final, override


def make_reader(
    prompt: str, continuation_prompt: str, continuation_indent: Callable[[str], str | None]
) -> Callable[[], str]:
    from _pyrepl.commands import Command  # pyright: ignore[reportMissingTypeStubs]
    from _pyrepl.historical_reader import HistoricalReader  # pyright: ignore[reportMissingTypeStubs]
    from _pyrepl.unix_console import UnixConsole  # pyright: ignore[reportMissingTypeStubs]

    @final
    class AcceptOrContinue(Command):
        @override
        def do(self) -> None:
            source = reader.get_unicode()
            indent = continuation_indent(source)
            if indent is None:
                self.finish = True
            else:
                reader.pos = len(source)
                reader.insert("\n" + indent)

    @final
    class RizReader(HistoricalReader):
        @override
        def calc_screen(self) -> list[str]:
            # The editor counts a raw tab as one column. Render it as a blank
            # two-column character so the cursor tracks the visible indent.
            source = self.buffer
            self.buffer = ["\u3000" if char == "\t" else char for char in source]
            try:
                return super().calc_screen()
            finally:
                self.buffer = source

    console = UnixConsole(
        sys.stdin.fileno(), sys.stdout.fileno(), encoding=sys.stdin.encoding or "utf-8"
    )
    reader = RizReader(console=console)
    reader.can_colorize = False
    reader.ps1 = reader.ps2 = prompt
    reader.ps3 = reader.ps4 = continuation_prompt
    reader.commands["accept"] = AcceptOrContinue
    reader.bind(r"\t", "self-insert")
    return reader.readline
