"""Synchronous execution policy shared by the CLI and interactive shell."""

from pathlib import Path
import sys

from ._aoc2026 import ReadFileRequest
from .eval import Value
from .result import Err, Ok, Result
from .runtime import Finished, OutputRequest, Runtime, Suspended
from .string import String
from .unit import Unit
from .variant import Failure, Success


def _read_file(path: str) -> Result[Value]:
    try:
        text = Path(path).read_text(encoding="utf-8", newline="")
    except (OSError, ValueError) as error:
        return Ok(Failure(String(str(error))))
    return Ok(Success(String(text)))


def evaluate(source: str, runtime: Runtime) -> Result[Value]:
    started = runtime.start(source)
    if isinstance(started, Err):
        return started
    computation = started.value
    event = computation.advance()
    while True:
        match event:
            case Finished(result):
                return result
            case Suspended(OutputRequest(text)):
                _ = sys.stdout.write(text)
                event = computation.resume(Ok(Unit()))
            case Suspended(ReadFileRequest(path)):
                event = computation.resume(_read_file(path))
            case Suspended():
                raise RuntimeError("console cannot resolve this suspension")
            case _:
                event = computation.advance()
