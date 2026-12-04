<p align="center">
  <img src="docs/assets/banner.png" alt="Shiftwise — automatic model & effort shifting for Claude Code" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-14B8A6" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-7C3AED" alt="Claude Code plugin">
  <img src="https://img.shields.io/badge/dependencies-0-2DD4BF" alt="zero dependencies">
  <a href="docs/BENCHMARK.md"><img src="https://img.shields.io/badge/benchmark-reproducible-0B1020" alt="reproducible benchmark"></a>
</p>

**Shiftwise** starts every Claude Code task on the cheapest model that can do it, checks the result with your own tests, and shifts up to a stronger model only when the tests fail. It sets the effort level the same way.

On a benchmark of 17 coding tasks graded by hidden tests, Shiftwise cost **0.038 $ per task, against 0.325 $ for Claude Opus 5.5 at high effort (−88 %)**. Every task passed.

---

## Results

17 tasks (12 short, 3 long and ambiguous, 2 hard ones checked against SQLite and `dateutil` on hundreds of random cases). Each run is a real Claude Code session, graded by tests the model never sees. Costs are Claude Code's own figures, at list prices.

| Configuration | Tasks passed | Cost per task | vs Opus high |
|---|---|---|---|
| Claude Opus 5.5, high effort | 98 % | 0.325 $ | — |
| Claude Sonnet 5.5, high effort | 100 % | 0.111 $ | −66 % |
| **Shiftwise, `economy` profile** | **100 %** | **0.038 $** | **−88 %** |
| Shiftwise, `balanced` profile | 95 % | 0.076 $ | −77 % |

Head-to-head, with the main session on Opus high as their authors recommend, two other routing plugins saved nothing on the same tasks: [better-model](https://www.npmjs.com/package/better-model) cost +15 % and [claude-model-router](https://github.com/jdogresorg/claude-model-router) +3 %. Both route only sub-agents. Shiftwise also changes the model of the main session. Full study: [docs/COMPARATIF.md](docs/COMPARATIF.md) (French). How to reproduce it: [docs/BENCHMARK.md](docs/BENCHMARK.md).

> **What the numbers mean.** The saving is in dollars and usage quota, not raw token count: a cheaper model costs up to 40× less per token, even when it reads slightly more. On this benchmark Haiku 5.5 alone also passed every task. What Shiftwise adds on top is the safety net: when your tests fail, it moves to a stronger model and retries on its own.

## How it works

```
your request ──► classify (local, 0 tokens) ──► start low: Haiku / Sonnet + effort
                                                     │
                     run your tests locally (0 tokens)
                                                     │
                    pass ──► done            fail ──► write a handoff, shift up one gear, retry (max 2)
```

- **Routing.** Each request gets a tier, from T0 (trivial) to T6 (frontier), from local rules and your project profile. Uncertain or risky tasks start one gear higher. When the prompt points to a file (`Read LOT-14.md and do it`), that file is read and classified too.
- **Verification.** After a code change, `sw` runs your test command itself. It costs no tokens.
- **Escalation.** Failing tests move the task up one gear: Haiku → Sonnet → Opus → Opus xhigh → Fable. If most checks already pass, the same model gets one "finish" turn first; a custom check can report progress with a `SHIFTWISE_PROGRESS 7/9` line. Read-only questions never escalate.
- **Learning.** Per project and per kind of task, Shiftwise starts one gear higher when a kind often needs to climb, and one gear lower after a run of clean first-try passes.
- **Handoffs.** Before every model change, Shiftwise writes a handoff document (context, progress, decisions) that the incoming model reads first.
- **Sub-agents.** Every `Agent` call gets a model and an effort level. A sub-agent never runs on a model more expensive than the session's unless a failure was verified.
- **Cache-aware.** Shiftwise shifts down only when the expected savings exceed the cost of rewriting the prompt cache, which is the largest line on the bill.
- **Output compaction.** Long test, build, git and install logs are cut down to failures and a summary. The exit code is kept, and your permission rules still apply.

## Install

Requirements: Claude Code ≥ 2.1.292 and `python3` ≥ 3.8. No other dependencies.

```bash
claude plugin marketplace add gphinees/shiftwise
claude plugin install shiftwise@shiftwise
```

> **Scope.** Installed with the default user scope, Shiftwise's hooks run in **every** Claude Code session on the machine, scheduled and automated ones included. To limit it to one project, install it there: `claude plugin install shiftwise@shiftwise --scope project`.

Then, in Claude Code:

```
/shiftwise:autopilot       # installs the `sw` command (~/.local/bin/sw)
/shiftwise:setup-profile   # optional: describes your project so routing fits it
```

## Usage

```bash
sw                      # Claude Code on autopilot: model and effort chosen for every request
sw --yes-edits          # don't ask before Edit/Write
sw -- --resume <id>     # anything after -- is passed to claude
```

**Without a terminal (CI, scripts, automated pipelines):**

```bash
sw -p "Fix the discount bug in compute_total" --yes-edits --json          # one request, JSON report on stdout
sw --prompt-file LOT-14.md --allow-all --summary-file report.json       # multi-line request from a file
```

The JSON report contains the real cost, the models used, every shift, the verification result and an Opus-price estimate. Logs go to stderr. If `claude` isn't on the `PATH` (WSL `bash -c`, cron, CI), `sw` also looks in `~/.local/bin` and the other usual install locations. You can also point to it explicitly: `SW_CLAUDE_BIN=/path/to/claude`.

Inside a session: `/cost` (real cost against the same work billed at Opus prices), `/status`, `/pin opus high` (pin a model), `/auto` (resume automatic routing), `/quit`. To see cumulative savings for the project: `python3 <plugin>/scripts/shiftwise.py report`.

**Plain `claude` with the plugin** also works. Sub-agents are routed, handoffs are written and logs are compacted. But Claude Code doesn't let a plugin change the model of the main conversation, so most of the savings need `sw`. If you stay in plain `claude`, start it on Sonnet (`claude --model sonnet`).

| Command | What it does |
|---|---|
| `/shiftwise:route <task>` | explains the routing decision for a task |
| `/shiftwise:handoff` | writes a handoff document now |
| `/shiftwise:audit` | checks what costs tokens every session (CLAUDE.md, MCP servers) |
| `/shiftwise:setup-profile` | creates the project profile `.claude/shiftwise.json` |
| `/shiftwise:autopilot` | installs `sw` |

Plugin agents: `scout` (search), `verifier` (runs tests), `implementer` (well-specified changes), `architect` (design), `reviewer` (code review), `deep-solver` (hardest problems).

## Configuration

Defaults live in [`config/policy.json`](config/policy.json). You can override any key in `.claude/shiftwise.json` (per project, under `policy`) or in `~/.claude/shiftwise.json`.

| Key | Default | Meaning |
|---|---|---|
| `profile` | `auto` | `economy` when a test command is configured or detected (escalation can then be verified); otherwise `quality`, which starts at the estimated tier because no safety net is possible |
| `limits.max_model` | `fable` | set to `opus` if Claude Fable 5.2 isn't available on your account |
| `autopilot.test_command` | auto-detected | `npm test`, `make test`, `pytest`, `manage.py test`, `test*.sh`… Set it yourself when the tests need a database or a custom runner, e.g. Odoo: `"odoo -d test_db --test-tags /my_module --stop-after-init"` |
| `autopilot.finish_ratio` | `0.8` | when at least this share of checks pass, `sw` asks the same model to finish before shifting up |
| `autopilot.max_auto_escalations` | `2` | retries at a higher gear per request |
| `savers.compact_output` | `true` | compact noisy command output |
| `savers.terse` | `false` | telegraphic answers (no measurable gain on the benchmark) |

You can override routing for a single prompt: `sw:off`, `sw:opus`, `sw:effort=high`, `sw:t4`. More in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Limits, honestly

- The benchmark is ours: self-contained Python tasks, 1 to 3 runs per cell. Differences under ~15 % are noise. [Reproduce it](docs/BENCHMARK.md), or add your own tasks.
- No task in it makes Haiku fail repeatedly, so the safety net is proven on one case only.
- `sw` drives Claude Code through its `stream-json` control protocol, the same one the Agent SDK uses. That protocol isn't a documented public API. If a future version refuses model switches, `sw` turns routing off and says so.
- The project map, telegraphic answers and output compaction had no measurable effect on this benchmark. Details in [docs/COMPARATIF.md](docs/COMPARATIF.md).

## Contributing

Issues and pull requests are welcome. New benchmark tasks are especially useful, mainly ones where small models fail. Run the checks before submitting:

```bash
python3 -m unittest discover -s tests
claude plugin validate .
```

## License

[MIT](LICENSE)
