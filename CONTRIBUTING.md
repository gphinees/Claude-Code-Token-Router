# Contributing to Shiftwise

Thanks for helping. Both Issues and pull requests are welcome.

## Before you open a pull request

```bash
python3 -m unittest discover -s tests   # must pass (no API calls, a few seconds)
claude plugin validate .                # if Claude Code is installed
```

- Keep the plugin dependency-free: Python 3.8+ standard library only.
- Hooks must fail open: an error is logged to `.shiftwise/state/` and never blocks the user.
- Any change to the default policy (`config/policy.json`) should come with benchmark numbers, measured before and after.

## Most useful contributions

1. **Benchmark tasks where small models fail.** Add a prompt to `bench/tasks.json` and a grader to `bench/hidden/`. The grader must fail on the starting fixture and pass on a reference solution. Check both before you submit.
2. **Results on your own projects.** Run `python3 bench/run.py` with your own suite and share the report.
3. Routing rules, in French and English (`config/policy.json` → `kinds`).

## Benchmarks cost money

Every benchmark run is a real Claude Code session billed to your account. Start with `--reps 1` on a few tasks.
