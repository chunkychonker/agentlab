"""Runs every offline test and prints one stable line per test to stdout.

``python3 -m unittest`` works too, but it writes to stderr and prints a timing
line, so its output cannot be checked against the README. This runner prints
each test's docstring, in a fixed order, and nothing that varies between runs.
Exit 0 when all pass, 1 otherwise.
"""

import sys
import unittest

MODULES = ("test_tooldef", "test_url_sources", "test_provenance", "test_outcomes", "test_run_live")


def _flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _flatten(item)
        else:
            yield item


def main() -> int:
    loader = unittest.TestLoader()
    tests = [t for name in MODULES for t in _flatten(loader.loadTestsFromName(name))]
    failed = 0
    for test in tests:
        result = unittest.TestResult()
        test.run(result)
        label = test.shortDescription() or test.id()
        problems = result.failures + result.errors + result.unexpectedSuccesses
        if problems or result.skipped:
            failed += 1
            print(f"FAIL {label}")
            for _, trace in result.failures + result.errors:
                print(trace)
        else:
            print(f"ok  {label}")
    print()
    if failed:
        print(f"{failed} of {len(tests)} self-tests failed.")
        return 1
    print(f"All {len(tests)} self-tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
