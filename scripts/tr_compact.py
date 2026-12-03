#!/usr/bin/env python3
"""Compact noisy command output read on stdin (RTK-style), keeping what the model needs.

- <= 60 lines: unchanged.
- failure markers (tests, builds, installs): every marker line + 6 lines of context, then the summary tail.
- git diff/show: file headers, hunk headers and at most 30 changed lines per file.
- otherwise (logs, listings): first 40 + last 15 lines and the number of lines skipped.
"""
import re
import sys

MARK = re.compile(r"(FAIL|ERROR|Error|error[:\[]|Traceback|assert|Assertion|Exception|panicked|warning:|WARN|✗|✕|"
                  r"\bpassed\b|\bfailed\b|skipped|^Ran \d+|^OK|^FAILED|Tests?:|test result|^\s+File \")")


def compact(lines):
    n = len(lines)
    if n <= 60:
        return lines, None
    if any(l.startswith("diff --git") for l in lines[:5]) or (lines and lines[0].startswith("commit ") and any(l.startswith("diff --git") for l in lines)):
        out, per_file = [], 0
        for l in lines:
            if l.startswith(("diff --git", "commit ", "@@", "+++", "---", "Author:", "Date:")):
                out.append(l)
                per_file = 0 if l.startswith("diff --git") else per_file
            elif l.startswith(("+", "-")) and per_file < 30:
                out.append(l)
                per_file += 1
        return out[:400], "diff compacté : %d → %d lignes" % (n, min(len(out), 400))
    marks = [i for i, l in enumerate(lines) if MARK.search(l)]
    if marks and len(marks) < n * 0.8:
        keep, ctx = [], -1
        for i, l in enumerate(lines):
            if i in marks:
                ctx = i + 6
            if i <= ctx:
                keep.append(l)
        keep = keep[:250]
        tail = [l for l in lines[-5:] if l not in keep[-5:]]
        return keep + (["…"] + tail if tail else []), "%d → %d lignes (échecs, avertissements et résumé conservés)" % (n, len(keep) + len(tail))
    return lines[:40] + ["… (%d lignes omises) …" % (n - 55)] + lines[-15:], "%d → 56 lignes (début et fin conservés)" % n


def main():
    lines = sys.stdin.read().splitlines()
    out, note = compact(lines)
    if note:
        print("[token-router] sortie compactée : " + note)
    print("\n".join(out))


if __name__ == "__main__":
    main()
