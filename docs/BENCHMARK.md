# Reproduce the token-router benchmark

Everything needed is in `bench/`. Each run is a real Claude Code session; quality is checked by **hidden tests** the model never sees (`bench/hidden/`), and cost comes from Claude Code's own `total_cost_usd` (list prices).

## Suites

| Suite | Tasks | Grading |
|---|---|---|
| `bench/tasks.json` + `bench/fixture` | 12 short (typo → parser, thread-safe queue), 3 long and ambiguous (L1–L3), 2 hard (H1 mini-SQL, H2 iCalendar recurrence) | hidden tests; H1 against **SQLite**, H2 against **dateutil** over hundreds of random cases; library use is detected and rejected |
| `bench/tasks_real.json` (psf/requests) | 6 code-location questions | exact answer |
| `bench/tasks_django.json` (django/django, 2 943 files) | 6 code-location questions | exact answer |

Every grader was checked in both directions: it fails on the starting code and passes on a reference solution.

## Commands

```bash
# Fixed models (no plugin)
python3 bench/run.py --configs haiku-medium,sonnet-high,opus-high --tasks all --reps 3

# token-router, full autopilot (routing + local test verification + automatic escalation)
python3 bench/run.py --configs autopilot-economy,autopilot-balanced --tasks all --reps 3

# Competitors (main session on Opus high), after fetching them into a folder:
#   npm pack better-model && tar xzf better-model-*.tgz            -> $DIR/bm/package
#   git clone https://github.com/jdogresorg/claude-model-router    -> extract its routing block to $DIR/cmr_snippet.md
BENCH_COMPETITORS_DIR=$DIR python3 bench/run.py --configs better-model,claude-model-router --tasks all --reps 3

# Real repositories
bench/fetch_real.sh /tmp/requests && python3 bench/run.py --suite real --fixture-dir /tmp/requests --configs haiku-medium,sonnet-high --tasks all

# Report
python3 bench/analyze.py            # -> bench/results/REPORT.md
```

Permissions are least-privilege (edits auto-accepted inside a temporary copy, Bash limited to read and test commands). Runs cut by an account usage limit are excluded automatically. Expect about 5 to 30 $ (list prices) per full configuration × 3 repetitions.

## Known limits

- Small number of repetitions (2–3 per cell): differences under ~15 % are within noise.
- Tasks are self-contained Python. Results on your own stack may differ; add a suite by writing a `tasks_<name>.json` and graders.
- Claude Fable 5.2 could not be tested on the measuring account.
