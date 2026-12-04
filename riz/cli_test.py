"""Exercise the installed command and module entry point as real processes."""

from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("command", [["riz"], [sys.executable, "-m", "riz"]])
def test_script_entry_points(command: list[str], tmp_path: Path):
    script = tmp_path / "example.riz"
    _ = script.write_text("fn half(n):\n\tn / 2\nhalf(5)\n", encoding="utf-8")
    result = subprocess.run([*command, str(script)], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout == ""
    assert result.stderr == ""


@pytest.mark.parametrize(
    ("source", "error"),
    [
        ("1 +", "RizParseError"),
        ("fn half(n):\n  n / 2", "RizParseError"),
        ("True + 1", "RizTypeError"),
        ("1 / 0", "RizDivisionByZeroError"),
    ],
)
def test_script_errors(source: str, error: str, tmp_path: Path):
    script = tmp_path / "bad.riz"
    _ = script.write_text(source, encoding="utf-8")
    result = subprocess.run(["riz", str(script)], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == f"{script}: error: {error}\n"


@pytest.mark.parametrize("source", ["", " \n", "answer = 42\n", "()\n"])
def test_unit_scripts_are_silent(source: str, tmp_path: Path):
    script = tmp_path / "silent.riz"
    _ = script.write_text(source, encoding="utf-8")
    result = subprocess.run(["riz", str(script)], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout == result.stderr == ""


@pytest.mark.parametrize("contents", [None, b"\xff"])
def test_unreadable_script(contents: bytes | None, tmp_path: Path):
    script = tmp_path / "unreadable.riz"
    if contents is not None:
        _ = script.write_bytes(contents)
    result = subprocess.run(["riz", str(script)], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.startswith(f"{script}: error: ")
    assert "Traceback" not in result.stderr


def test_no_file_opens_repl():
    result = subprocess.run(
        ["riz"], input="2 + 3\nexit\n", capture_output=True, text=True
    )
    assert result.returncode == 0
    assert result.stdout == "riz> 5\nriz> "
    assert result.stderr == ""


@pytest.mark.skipif(sys.platform != "darwin", reason="regression in the macOS terminal editor")
def test_terminal_repl_automatically_indents():
    import os
    import pty
    import select
    from time import monotonic

    master, terminal = pty.openpty()
    try:
        with subprocess.Popen(
            ["riz"],
            stdin=terminal, stdout=terminal, stderr=terminal,
            env={**os.environ, "TERM": "xterm-256color", "TERM_PROGRAM": "Apple_Terminal"},
        ) as shell:
            output = b""

            def expect(expected: bytes) -> None:
                nonlocal output
                deadline = monotonic() + 5
                while expected not in output:
                    readable, _, _ = select.select([master], [], [], max(0, deadline - monotonic()))
                    assert readable, output
                    chunk = os.read(master, 4096)
                    assert chunk, output
                    output += chunk
                _, _, output = output.partition(expected)

            try:
                expect(b"riz> ")
                for line in (b"fn answer():", b"while False:", b"0", b"\x7f(40 +", b"2)"):
                    _ = os.write(master, line + b"\r")
                    expect(b"...| ")
                _ = os.write(master, b"\r")
                expect(b"riz> ")
                _ = os.write(master, b"answer()\r")
                expect(b"42\r\n")
            finally:
                if shell.poll() is None:
                    shell.kill()
    finally:
        os.close(master)
        os.close(terminal)


@pytest.mark.parametrize("command", [["riz"], [sys.executable, "-m", "riz"]])
def test_script_prints_only_explicit_output(command: list[str], tmp_path: Path):
    script = tmp_path / "output.riz"
    _ = script.write_text(
        'fn say(text): print(text)\nsay("héllo")\nprint("")\n42\n',
        encoding="utf-8",
    )
    result = subprocess.run([*command, str(script)], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout == "héllo\n\n"
    assert result.stderr == ""


def test_riz_script_reads_utf8_input_with_original_line_endings(tmp_path: Path):
    _ = (tmp_path / "input.txt").write_bytes("café\r\nsecond\rthird\n".encode("utf-8"))
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    script = scripts / "read.riz"
    _ = script.write_text(
        "fn read(path): use.aoc2026.read_file(path)\n"
        + 'match read("input.txt"):\n'
        + '\tOk(text): print(if text == "café\\r\\nsecond\\rthird\\n": "preserved" else: "changed")\n'
        + "\tErr(message): print(message)\n",
        encoding="utf-8",
    )
    result = subprocess.run(["riz", str(script)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout == "preserved\n"
    assert result.stderr == ""


@pytest.mark.parametrize("contents", [None, b"\xff"])
def test_riz_script_can_match_file_read_errors(contents: bytes | None, tmp_path: Path):
    if contents is not None:
        _ = (tmp_path / "input.txt").write_bytes(contents)
    script = tmp_path / "read.riz"
    _ = script.write_text(
        'match use.aoc2026.read_file("input.txt"):\n'
        + '\tOk(text): print("unexpected success")\n'
        + '\tErr(message): print("handled read error")\n',
        encoding="utf-8",
    )
    result = subprocess.run(["riz", str(script)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout == "handled read error\n"
    assert result.stderr == ""


def test_repl_prints_output_and_preserves_value_echo():
    result = subprocess.run(
        ["riz"], input='print("hello")\n2 + 3\nexit\n',
        capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert result.stdout == "riz> hello\nriz> 5\nriz> "
    assert result.stderr == ""


def test_extra_arguments_are_rejected():
    result = subprocess.run(
        ["riz", "one.riz", "two.riz"], capture_output=True, text=True
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert "unrecognized arguments" in result.stderr
