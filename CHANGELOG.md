# Changelog

Measured numbers come from the benchmark in `bench/` (see [docs/BENCHMARK.md](docs/BENCHMARK.md)).

## 1.6.0: Shiftwise
- Renamed from *token-router*: plugin `shiftwise`, terminal command `sw`, local data in `.shiftwise/`, prompt overrides `sw:*` (`tr:*` still accepted).
- Built-in command-output compaction (RTK-style; tests, git, installs, builds) is on by default. It is auto-allowed only when the original command already is. Telegraphic answers (Caveman-style) are available but off: neither showed a measurable effect on the benchmark.
- New logo, banner and README.

## 1.5.0: verified escalation
- `sw` runs your tests locally after each change (0 tokens) and shifts up one gear when they fail.
- Per-project learning of the start gear, a cache-aware break-even before shifting down, and an automatic profile (`economy` when the project has tests).
- Lower start gears: on 17 tasks graded by hidden tests, `economy` passed 100 % at 0.038 $ per task, against 0.325 $ for Opus high (−88 %).

## 1.4.0
- `sw`: streaming output, line editing, `/cost` (real cost against the same work at Opus prices), `report` across sessions, safe fallback if model switching is refused.
- Fixed a conflict between the sub-agent cap and router-requested delegations.

## 1.3.0
- Head-to-head against better-model and claude-model-router on the same tasks.
- Sub-agents are capped at the session's model unless a failure is verified. This removed a leak where Opus sub-agents made up about 90 % of the bill.

## 1.2.0
- Profiles: `economy`, `balanced`, `quality`.

## 1.1.0
- "Start low, escalate on verified failure" strategy, test-failure detection, project memory, configuration audit.

## 1.0.0
- First version: per-task model and effort routing, sub-agent routing, a handoff document before every model change, autopilot.
