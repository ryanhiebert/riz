Changelog
=========

All notable changes to this project will be documented in this file.

The format is loosely based on [Keep a Changelog](https://keepachangelog.com).

Unreleased
----------

### Added

- Typed `for` loops over built-in iterators. Use `for line in text.lines()` to
  traverse a string lazily with LF, CRLF, and CR line endings.
- An `if` without `else` runs its body when the condition is true and evaluates
  to `()` either way.
- A temporary built-in `use.aoc2026` module with integer parsing and formatting,
  immutable integer maps, and UTF-8 file reads for Advent of Code experiments.
- A complete [Day 1 solution](examples/aoc2026/day01.riz) that reads the input,
  ranks IDs by frequency, and solves both parts in Riz.

### Changed

- Block indentation now requires literal tabs. Convert leading spaces in
  existing blocks to tabs.
- The terminal and browser shells automatically indent blocks and parenthesized
  continuations, including in the macOS terminal.

[0.1] - 2026-10-17
-----------------

Initial experimental release of the Riz programming language.
Requires Python 3.14 or later.

### Added

- Static type inference, exact integers and ratios, products and destructuring,
  and exhaustive matching for `Option` and `Result` variants.
- A Python embedding API with typed host modules, native functions,
  and resumable computations.
- An `asyncio` driver and host-controlled output through suspension requests.
- Command-line script execution and an interactive shell.
- An experimental browser shell running the interpreter through Pyodide.

[0.1]: https://github.com/ryanhiebert/riz/releases/tag/0.1
