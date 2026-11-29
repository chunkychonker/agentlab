"""CLI: audit a context file and print which of its units are cut candidates.

The imperative shell. This file reads the files, reads the API key (only with
``--count-tokens``), and prints. Everything else is pure and lives in
``units.py``, ``classify.py``, ``tokens.py`` and ``render.py``.

Usage:
    python3 audit.py TARGET.md [--also-loaded OTHER.md ...] [--count-tokens]

Exit codes:
    0  report printed (always, whatever the classes are: this tool only reports)
    2  bad usage, a file missing/unreadable/not UTF-8, or --count-tokens
       without ANTHROPIC_API_KEY or without the anthropic package
An exception raised by the count_tokens API propagates as a traceback
(exit 1). The tool does not fall back to estimates when you asked for counts.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, TextIO

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # explicit, so isolated mode (-I) can import the core

from api_counter import ApiTokenCounter  # noqa: E402
from classify import classify  # noqa: E402
from render import render  # noqa: E402
from tokens import count_by_class  # noqa: E402
from units import split_units  # noqa: E402

EXIT_OK = 0
EXIT_USAGE = 2


class InputError(Exception):
    """A user-facing reason to exit 2. The message names the offending input."""


def _read_text(path: Path) -> str:
    """Return ``path`` decoded as UTF-8.

    Raises InputError (naming the path) if it is missing, unreadable, a
    directory, or not valid UTF-8. An empty file returns ``""``: empty is a
    valid file, not an error.
    """
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc.strerror or exc}") from exc
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InputError(f"{path} is not valid UTF-8 (byte {exc.start})") from exc


def _real_client() -> Any:
    """Build an Anthropic client from ANTHROPIC_API_KEY.

    Raises InputError if the key is unset/empty or the SDK is not installed.
    """
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise InputError("--count-tokens needs ANTHROPIC_API_KEY set (counting is free but authenticated)")
    try:
        import anthropic
    except ImportError as exc:
        raise InputError("--count-tokens needs the SDK: pip install -r requirements.txt") from exc
    return anthropic.Anthropic(api_key=key)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audit.py",
        description="Classify a context file's units as DUPLICATE, REPO_SPECIFIC or GENERIC.",
    )
    parser.add_argument("target", type=Path, help="the context file to audit, e.g. CLAUDE.md")
    parser.add_argument(
        "--also-loaded",
        type=Path,
        action="append",
        default=[],
        metavar="FILE",
        help="a file loaded in the same session; repeatable",
    )
    parser.add_argument(
        "--count-tokens",
        action="store_true",
        help="also report exact per-class counts via messages.count_tokens (needs ANTHROPIC_API_KEY)",
    )
    return parser


def run(
    argv: list[str],
    stdout: TextIO,
    stderr: TextIO,
    client_factory: Callable[[], Any] = _real_client,
) -> int:
    """Run the audit with injected streams and client factory. Returns the exit code.

    All inputs are read, and the client is built, before any output is
    written, so a usage error never leaves half a report behind.
    Failure modes: see the module docstring. argparse errors exit 2 by
    raising SystemExit.
    """
    args = _parser().parse_args(argv)
    try:
        target_text = _read_text(args.target)
        also_texts = [_read_text(path) for path in args.also_loaded]
        counter = ApiTokenCounter(client_factory()) if args.count_tokens else None
    except InputError as exc:
        print(f"audit.py: error: {exc}", file=stderr)
        return EXIT_USAGE

    also_units = [unit for text in also_texts for unit in split_units(text)]
    rows = classify(split_units(target_text), also_units)
    api_counts = count_by_class(rows, counter) if counter is not None else None

    stdout.write(f"target: {args.target}\n")
    stdout.write(f"also loaded: {', '.join(str(p) for p in args.also_loaded) or '(none)'}\n\n")
    stdout.write(render(rows, api_counts))
    return EXIT_OK


def main() -> int:
    return run(sys.argv[1:], sys.stdout, sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
