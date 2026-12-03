# token-router: automatic model and effort selection for Claude Code

`token-router` is a Claude Code plugin that turns on by itself at every session. For each task, it picks the **model** and **effort level** that fit, putting **output quality first, then token usage**, following Anthropic's official recommendations ([choosing a model](https://platform.claude.com/docs/fr/about-claude/models/choosing-a-model), [optimizing cost and intelligence](https://platform.claude.com/docs/fr/about-claude/models/optimizing-for-cost-and-intelligence)).

- **Main session, autonomously**: every request is classified (7 tiers, from Haiku 5.5 / low to Fable 5.2 / high). Two hands-off modes:
  - **`tr-claude`** (autopilot): switches the session's model **and** effort by itself before each request;
  - **regular `claude`** (`delegate` mode, the default): when a more capable model is needed, Claude runs the task through a sub-agent routed to that model, without asking you anything.
  If the current model fits, nothing is injected (0 extra tokens).
- **Sub-agents**: every `Agent` call gets its `model` and `effort` set automatically, for the plugin's 6 agents and for Claude Code's built-in agents alike.
- **Handoff documents**: one is generated **before every model change** (`/model`), plus a short brief for any sub-agent running on a different model. The incoming model is told to read it.

Analysis, detailed architecture, sources, hypotheses and doubts: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Installation

Requirements: Claude Code ≥ 2.1.292 (per-call `effort` parameter for sub-agents), `python3` ≥ 3.8 on the `PATH`.

```bash
# from GitHub
claude plugin marketplace add gphinees/Claude-Code-Token-Router
claude plugin install token-router@token-router-marketplace

# or from a local clone
claude plugin marketplace add /path/to/Claude-Code-Token-Router
claude plugin install token-router@token-router-marketplace
```

In a session: `/plugin marketplace add gphinees/Claude-Code-Token-Router` then `/plugin install token-router@token-router-marketplace`. To try it without installing: `claude --plugin-dir /path/to/Claude-Code-Token-Router`.

Then, once per project: **`/token-router:setup-profile`**. It analyzes the repository, asks you what the code can't tell it (goal, constraints, critical areas, access to Fable 5.2), and writes `.claude/token-router.json`.

### Recommended permissions

So the handoff runs without a prompt, add to `.claude/settings.json` (or accept the prompt the first time):

```json
{ "permissions": { "allow": ["Skill(token-router:handoff)", "Skill(token-router:route)"] } }
```

Also add `.token-router/state/` to your `.gitignore`. The handoffs in `.token-router/handoffs/` can be versioned or ignored, your choice.

## Autonomy: two ways to use it

| | `tr-claude` (autopilot) | regular `claude` + plugin |
|---|---|---|
| Main session's model | **switched automatically** before each request | unchanged (Claude Code doesn't let a plugin do it) |
| Main session's effort | **switched automatically** | unchanged |
| Task that needs more capability | the session switches (e.g. Haiku → Opus/high) | delegated to a sub-agent routed to the right model/effort |
| Sub-agents | routed automatically | routed automatically |
| Handoff before a model change | automatic (hook) + written by the outgoing model after 3 exchanges | automatic (sub-agent brief) |
| Interface | plain text, tool permissions asked in the terminal | full Claude Code interface |

### Install and run `tr-claude`

In Claude Code: **`/token-router:autopilot`** (installs the launcher at `~/.local/bin/tr-claude`). Then, at the project root:

```bash
tr-claude                 # asks before Bash, Edit, Write…
tr-claude --yes-edits     # Edit/Write without asking
tr-claude --allow-all     # never asks (isolated environments only)
tr-claude -- --resume <session-id>   # anything after -- goes to claude
```

In the session: `/status`, `/cost` (real cost vs the same work at Opus price), `/pin opus high` (pins, disables routing), `/auto` (re-enables), `/quit`. Other `/…` commands are passed to Claude. After a plugin update, run `/token-router:autopilot` again (the plugin's install path changes).

How it works: `tr-claude` runs `claude` in `stream-json` mode and, before each request, classifies it, then sends the `set_model` and `apply_flag_settings` (`effortLevel`) control requests, the mechanism the Agent SDK uses. Upgrades are immediate; downgrades wait for 2 consecutive light requests and a context under 90k tokens (a switch rewrites the prompt cache).

## v1.5 final result

Full `tr-claude` autopilot (routing + local tests + automatic escalation), 17 tasks checked by hidden tests:

| Configuration | Success | Cost / task |
|---|---|---|
| Opus 5.5 high | 98 % | 0.325 $ |
| Sonnet 5.5 high | 100 % | 0.111 $ |
| **tr-claude `economy` (default when the project has tests)** | **100 %** | **0.038 $ (−88 %)** |
| tr-claude `balanced` | 95 % | 0.076 $ (−77 %) |

Details and limits: [docs/COMPARATIF.md](docs/COMPARATIF.md). Reproduce: [docs/BENCHMARK.md](docs/BENCHMARK.md).

## Measured savings and token savers (v1.2)

Profile: `"policy": {"profile": "economy" | "balanced" | "quality"}` in `.claude/token-router.json` (or `TOKEN_ROUTER_PROFILE`). Comparison with other token-saving tools: [docs/COMPARATIF.md](docs/COMPARATIF.md).


Measured on the benchmark (`bench/`, 12 coding tasks checked by hidden tests, 3 repetitions; details in `bench/results/REPORT.md`). All configurations pass 100 % of the tasks, so cost is the only difference:

| Configuration | Success | Average cost / task | vs Opus high |
|---|---|---|---|
| Opus 5.5 / high, fixed | 100 % | 0.185 $ | — |
| Opus 5.5 / medium, fixed | 100 % | 0.161 $ | −13 % |
| v1.0 routing ("quality first") | 100 % | 0.147 $ | −21 % |
| Sonnet 5.5 / high, fixed | 100 % | 0.096 $ | −48 % |
| v1.1 routing ("start low, escalate on failure") | 100 % | 0.085 $ | −54 % |
| **v1.2, `balanced` profile (default)**: sub-agents capped at the session model | 100 % | **0.049 $** | **−74 %** |
| **v1.2, `economy` profile**: everything starts on Haiku except critical tasks | 100 % | **0.019 $** | **−90 %** |
| Haiku 5.5, fixed | 100 % | 0.008 $ | −96 % |

5-request conversation with `tr-claude` v1.1: **0.195 $** vs 0.401 $ for Opus high (−51 %) and 0.221 $ for Sonnet high, 6/6 successful.

Honest takeaways:
- the savings are in **dollars, not tokens** (Haiku reads more, but at 1/40 of Opus's price);
- on these well-scoped tasks Haiku alone is enough; v1.1 keeps a safety margin (risky tasks start on Sonnet);
- **automatic escalation verified in a real session**: failing test on Haiku → automatic switch to Sonnet/high, handoff read by the new model, no loop. It doesn't trigger on read-only questions;
- **the project map and concise style brought nothing**: on psf/requests (37 files) they cost +16 % (Sonnet), and on django/django (2,943 files) +30 % (Sonnet) and +20 % (Haiku), at equal accuracy, because Grep already finds code very well. They are **off by default** (`savers.project_map`, `savers.terse`), available as options.

- **`escalate` strategy (default)**: start low (Haiku / Sonnet), escalate one notch only on a *verified* failure: tests failing (`PostToolUse` hook) or user feedback. `tr-claude` escalates and retries automatically (2 times max). Risky tasks start at Sonnet high, critical ones at Opus high. `"strategy": "quality"` restores the old behaviour.
- **Project map** (`.token-router/map.md`, opt-in, see measurements above): files + functions + line numbers.
- **Memory** (`.token-router/memory.md`): decisions extracted at the end of each turn and re-injected (last 8) at the next session.
- **Concise style**: no preamble or recap, which cuts output tokens.
- **Test output compaction** (`savers.compact_output`, off by default because the rewritten command no longer matches `Bash(...)` permission rules): only failures + summary.
- **`/token-router:audit`**: overly long or stale CLAUDE.md, MCP servers to disable.

Measured suites: `bench/tasks.json` (fixture), `bench/tasks_real.json` (requests), `bench/tasks_django.json` (django). To measure on your project: `python3 bench/run.py --configs routed-escalate,opus-high --tasks all --reps 3`.

## Routing ladder

| Tier | When | Model / effort |
|---|---|---|
| T0 trivial | typo, renaming, formatting | Haiku 5.5 / low |
| T1 explore | search, reading, summary | Haiku 5.5 / medium |
| T2 routine | well-specified code or docs, testable | Sonnet 5.5 / high |
| T3 standard | everyday agentic coding (**default when uncertain**) | Opus 5.5 / medium |
| T4 complex | architecture, hard debugging, review, risky code | Opus 5.5 / high |
| T5 critical | combined risks, very hard tasks | Opus 5.5 / xhigh |
| T6 frontier | multi-hour autonomous work, deep research, Opus xhigh failure | Fable 5.2 / high |

Additional rules:
- a risk signal (security, payments, prod, data, compliance) sets a T4 floor, or T5 when several combine;
- a reported failure ("still doesn't work") escalates one tier;
- the profile can add floors (critical keywords and paths) and a cap (`max_model`).

## Usage

Nothing to do: the plugin works on its own. Useful commands:

| Command | Effect |
|---|---|
| `/token-router:route <task>` | explains the decision (tier, model, effort, reasons) and shows the session state |
| `/token-router:handoff` | writes a handoff document now |
| `/token-router:setup-profile` | creates or updates the project profile |
| `/token-router:autopilot` | installs the `tr-claude` autopilot |
| `python3 scripts/tr.py report` | cumulative real savings of `tr-claude` sessions in the project |

Overrides you can write in any prompt: `tr:off` (no routing), `tr:opus` / `tr:sonnet` / `tr:haiku` / `tr:fable`, `tr:effort=high`, `tr:t4`.

The plugin's agents (callable directly, e.g. "use token-router:reviewer"): `scout`, `verifier`, `implementer`, `architect`, `reviewer`, `deep-solver`.

## Configuration

Everything is in [`config/policy.json`](config/policy.json) (tiers, patterns, thresholds). Any key can be overridden in the project profile under `policy`, or in `~/.claude/token-router.json` for your personal preferences. Template: [`templates/token-router.json`](templates/token-router.json).

| Key | Default | Effect |
|---|---|---|
| `policy.main_session.on_upgrade` | `delegate` | `delegate`: the task runs autonomously in a sub-agent at the right level; `pause`: handoff, then ask for `/model` + `/effort`; `advise`: one line, then work |
| `policy.autopilot.downgrade_streak` | `2` | `tr-claude`: consecutive light requests before switching down |
| `policy.autopilot.authored_handoff_min_prompts` | `3` | `tr-claude`: exchanges after which the outgoing model writes the handoff |
| `policy.limits.max_model` | `fable` | caps the routing (`opus` if Fable 5.2 isn't available) |
| `policy.limits.min_tier` | `0` | quality floor for the whole project |
| `policy.subagents.respect_explicit_model` | `true` | keeps a `model` Claude chose, except on a risk signal |
| `policy.subagents.handoff` | `true` | brief written for sub-agents on a different model |
| `policy.handoff.require_authored` | `false` | asks for confirmation at `/model` if no written handoff exists |
| `critical.keywords` / `critical.paths` | — | T4 floor (configurable via `critical.floor_tier`) |

Decision log: `.token-router/state/decisions.log.jsonl`. Disable temporarily: `TOKEN_ROUTER_DISABLE=1`.

## Limits

- In regular `claude`, a plugin can't change the model or effort of the **main conversation**: the plugin works around it by delegating (`delegate` mode). For a real automatic switch of the session itself, use `tr-claude`.
- The classifier is deterministic (regexes, FR/EN): instant and token-free, but imperfect. Claude is told to flag a classification that contradicts its understanding of the project, and you can correct it with an override or a profile rule.
- See "Hypotheses" and "Doubts" in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#4-verifications-hypotheses-and-doubts).

## Tests

```bash
python3 -m unittest discover -s tests -v
claude plugin validate .
```

## License

MIT
