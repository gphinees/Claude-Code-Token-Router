#!/usr/bin/env python3
"""Compact noisy test output read on stdin: keep failures, errors, tracebacks and the summary.

Short outputs (<= 60 lines) pass through unchanged. Used by the token-router PreToolUse(Bash) hook.
"""
import re
import sys

KEEP = re.compile(r"(FAIL|ERROR|Error|error:|Traceback|assert|Assertion|Exception|panicked|✗|✕|"
                  r"passed|failed|skipped|^Ran \d+|^OK|^FAILED|Tests?:|test result|^=+|^-+$|^\s+File \")")


def main():
    lines = sys.stdin.read().splitlines()
    if len(lines) <= 60:
        print("\n".join(lines))
        return
    keep, ctx = [], 0
    for i, line in enumerate(lines):
        if KEEP.search(line):
            keep.append(line)
            ctx = 6  # a few lines of context after a failure marker
        elif ctx > 0:
            keep.append(line)
            ctx -= 1
    keep = keep[:250] + (["… (%d lignes coupées)" % (len(keep) - 250)] if len(keep) > 250 else [])
    tail = lines[-5:]
    print("[token-router] sortie compactée : %d → %d lignes (échecs + résumé conservés)" % (len(lines), len(keep) + len(tail)))
    print("\n".join(keep + ["…"] + tail))


if __name__ == "__main__":
    main()
