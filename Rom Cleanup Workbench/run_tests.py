# Rom Cleanup Workbench
# Copyright (C) 2026 M. Kärcher
#
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License along with this program.
# If not, see <https://www.gnu.org/licenses/>.

"""Runs the tests: --quick during the day, --full (or --rest after it) before a push.

--quick leaves out the tests of the terminal version (classes with "Terminal" in their name): Textual's
Pilot waits for every screen, so they take about 10 of the 13 minutes of the whole suite (measured
2026-12-09: 151 tests 595 s, the other 695 tests 165 s). Everything else stays in, the window too.
--rest runs only those: after a --quick that passed it completes the whole suite, so that no test runs twice
(Merkliste 182); only while the program has not changed since, otherwise --full once.
--full runs all of them. Further arguments name test classes or tests to run on their own, e.g.
    python run_tests.py EnrichTests IncludedCollectionsTests
"""

from __future__ import annotations

import sys
import time
import unittest

MODULE = "test_rom_cleanup_workbench"
SLOW_MARK = "Terminal"  # the classes --quick leaves out


def _cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _cases(item)
        else:
            yield item


def build(mode: str, names: list[str]) -> unittest.TestSuite:
    loader = unittest.TestLoader()
    if names:
        return loader.loadTestsFromNames([f"{MODULE}.{name}" for name in names])
    suite = loader.loadTestsFromName(MODULE)
    if mode == "full":
        return suite
    return unittest.TestSuite(case for case in _cases(suite) if (SLOW_MARK in type(case).__name__) == (mode == "rest"))


def main(argv: list[str]) -> int:
    mode = "full" if "--full" in argv else "rest" if "--rest" in argv else "quick"
    names = [arg for arg in argv if not arg.startswith("--")]
    suite = build(mode, names)
    label = "chosen" if names else mode
    print(f"{label}: {suite.countTestCases()} tests", flush=True)
    start = time.monotonic()
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    print(f"{label}: {time.monotonic() - start:.0f} s", flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
