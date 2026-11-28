# token-router: analysis, architecture and justifications

This document follows the requested steps: (1) analyze the project and the task types, (2) propose the architecture, (3) describe the implementation, (4) list the facts that were checked, the hypotheses and the open doubts.

Reference sources:
- [Choisir un modèle](https://platform.claude.com/docs/fr/about-claude/models/choosing-a-model) (*choosing-a-model*)
- [Optimiser coût et intelligence](https://platform.claude.com/docs/fr/about-claude/models/optimizing-for-cost-and-intelligence) (*cost-intelligence*)
- Claude Code docs: plugins, sub-agents, hooks, model-config (code.claude.com/docs)

---

## 1. Analysis

### 1.1 The project

The project description in the request was left as a placeholder (`[décrire le projet, son stack et ses contraintes, à compléter]`) and the repository was empty. **Hypothesis:** the plugin can't hard-code a project description, so it reads one. Each project gets a **profile** (`.claude/token-router.json`: description, stack, constraints, critical areas, limits). Every routing decision is based on it, and the `setup-profile` skill creates it by analyzing the repository. With no profile, a quick detection (manifests, extensions, tests, CI) stands in, and Claude offers to create the profile.

### 1.2 Task types and what they need

| Task type | Examples | What really matters | Signal that it's checkable |
|---|---|---|---|
| Trivial | typo, renaming, formatting | speed, cost | immediate diff |
| Exploration | "where is X", listing, summary | reading volume, not reasoning | the found fact |
| Routine | test, field, endpoint, docs | correctness on a clear spec | tests |
| Standard | feature, bug fix | judgment plus agentic coding | tests plus review |
| Complex | architecture, hard debugging, review, performance | reasoning depth | hard to check |
| Critical | security, payments, prod, data migration | zero tolerance for error | often irreversible |
| Frontier | multi-hour autonomous work, deep research, failure of the lower level | maximum capability | long |

On top of the type, three cross-cutting signals modulate the level. **Risk**: an error is costly or irreversible. **Size**: many files, many steps. **Failure feedback**: the user says it still doesn't work.

### 1.3 Constraints imposed by Claude Code (verified, see §4)

1. **From a hook, the plugin cannot change the main session's model or effort.** Neither `/model` nor a live settings edit works: tested, the file is reloaded (`ConfigChange` fires) but the model stays the same. However, a process that **drives** Claude Code in `stream-json` mode can send the `set_model` and `apply_flag_settings` (`effortLevel`) control requests used by the Agent SDK. Tested: Haiku → Sonnet mid-session, with `PreModelSwitch` firing (`source: "sdk"`). Hence two autonomous modes (§2.5).
2. **It can change each sub-agent's model and effort.** A `PreToolUse` hook on the `Agent` tool returns `updatedInput` with `model` (an alias) and `effort`.
3. **It can act before each model switch.** The `PreModelSwitch` hook runs *before* the switch (`from_model`, `to_model`, `transcript_path`), and `PostModelSwitch` injects context into the incoming model.

---

## 2. Architecture

```
                 ┌──────────────────────── hooks/hooks.json ────────────────────────┐
 user prompt ──► UserPromptSubmit ─► classify() ─► compare to current model/effort
                 │                         │            └► [token-router] recommendation (pause|advise)
                 │                         ▼
 Agent call ───► PreToolUse(Agent) ─► classify() + agent bounds ─► updatedInput{model,effort}
                 │                                               └► sub-agent brief
 /model X ─────► PreModelSwitch ─► automatic handoff document (transcript + git)
                 PostModelSwitch ─► "read the handoff" injected into the new model
 startup ──────► SessionStart ─► project profile + routing policy (≈250 tokens)
                 └──────────────────────────────────────────────────────────────────┘
 Skills: routing (policy) · handoff (written handoff) · route (explain) · setup-profile
 Agents: scout · verifier · implementer · architect · reviewer · deep-solver
```

### 2.1 Model selection: a 7-tier ladder

| Tier | Model / effort | Basis in the docs |
|---|---|---|
| T0 trivial | Haiku 5.5 / low | Haiku = "lowest latency and price"; `low` for simple tasks |
| T1 explore | Haiku 5.5 / medium | Haiku is named for "sub-agent tasks" and high volume; its default effort is `medium` |
| T2 routine | Sonnet 5.5 / high | Sonnet = "speed and capability for everyday coding"; its default effort is `high`. On the SWE-bench Pro subset, Sonnet 5.5 high resolves 87.6% at $0.11 per resolved task, comparable to Opus 5.5 low (87.4%, $0.12) |
| T3 standard | Opus 5.5 / medium | "Most workloads start with Claude Opus 5.5"; its default effort is `medium` (92.8%, $0.22 on the same subset). **Default level when uncertain.** |
| T4 complex | Opus 5.5 / high | "Use a minimum of `high` for intelligence-sensitive work". Raise effort before switching models |
| T5 critical | Opus 5.5 / xhigh | *choosing-a-model*, option 2: go to Fable only "if evaluations at `xhigh` or `max` still fall short" |
| T6 frontier | Fable 5.2 / high | "Highest available capability", multi-hour sessions, deep research; "start at `high`" (gains above it are uneven) |

**Quality first, then tokens.** This shows up in four rules:
- uncertainty → T3 (the documented starting point), never lower;
- when several task types match, the most *specific* signal wins, and on a tie the highest tier wins;
- risk signals (security, payments, prod, data, compliance) set a T4 **floor**, and T5 when two or more of them combine;
- a reported failure escalates one tier from the previous recommendation. This follows the doc: "quality insufficient: if you lowered effort, restore it; otherwise move to the next tier at its default effort". The ladder raises effort first (T3→T4→T5), then the model (T5→T6).

**Tokens** come second, but they count:
- the classifier is deterministic (regexes, no LLM call), so 0 tokens and a few ms;
- the per-prompt injection is **silent** when the current model fits;
- no main-session downgrade for a one-off light task: the hook suggests **delegating** to a Haiku sub-agent instead. Changing model or effort rewrites the prompt cache ("changing `effort`... invalidates the cache"; caches are tied to the model), so a downgrade is only suggested after a streak (3 prompts at least 2 ranks below) and with a context under 60k tokens;
- recommendations aren't repeated (one per model/effort pair per 4 prompts).

### 2.2 Effort selection

Effort is part of the tier (see table). For the main session, if the model is right but the effort is too low, Claude is told to suggest `/effort X`. That's a change with no handoff, since the model doesn't change. Per the docs, effort is "often a more effective lever than switching models", hence the T3→T4→T5 progression on Opus before Fable.

### 2.3 Sub-agents

**Automatic routing (all agents, built-in ones included).**

The `PreToolUse(Agent)` hook classifies the `description + prompt` of the delegation, then applies:
- **Plugin agents**: their declared tier, which escalates by at most N tiers if the task demands it (e.g. `scout` T1 → T2 maximum). An exploration agent never jumps to Opus because of a word like "security".
- **Built-in agents**: floors (`Explore` ≥ T1, `Plan` ≥ T4, `general-purpose` = classification).
- **Explicit `model`** set by Claude: kept (Claude knows the project), unless a risk signal requires a more capable model (quality safeguard).
- **`fork`**: ignored, because a fork inherits the session's model and effort.

**The plugin's agents** (frontmatter `model` + `effort`, adjusted by the hook):

| Agent | Model / effort | Role | Tools |
|---|---|---|---|
| `scout` | haiku / medium | search, reading, summary | read-only |
| `verifier` | haiku / low | tests, lint, build → PASS/FAIL report | Bash, read |
| `implementer` | sonnet / high | well-specified, testable changes | edit |
| `architect` | opus / high | design, options, plan | read-only |
| `reviewer` | opus / high | critical review before shipping | read-only |
| `deep-solver` | fable / high | very hard or long problems | full |

The `routing` skill sets the delegation policy, aligned with the doc's orchestrator pattern. Delegation pays off for **independent** pieces or reading-heavy work. A dependent chain that fits in context stays on a single model. Prefer "low effort, then rerun only the failures at higher effort" when the result is checkable (about 40% cheaper than all-`high` for the same success rate).

### 2.4 Handoff documents

| When | Who writes | Content |
|---|---|---|
| A higher model is recommended (`pause` mode) | the outgoing model, via the `handoff` skill (`*-authored.md`) | context, goal and done criterion, progress, decisions and their reasons, key files, hypotheses and doubts, pitfalls, first action |
| **Every** `/model` (guaranteed, even without a recommendation) | `PreModelSwitch` hook (`*-switch.md`), mechanical | goal, recent requests, todos (done/in progress/to do), decisions found in the replies, modified files, commands, sub-agents, git status/log, last reply, cache-rewrite cost estimate, instructions for the incoming model |
| Sub-agent on a different model from the session | `PreToolUse` hook (`*-subagent-*.md`) | mission, routing reason, session goal, decisions, modified files; a one-line pointer is added to the prompt |
| After the switch | `PostModelSwitch` hook | injects the handoff paths and tells the model to read them before continuing |

The automatic document links to the latest written handoff if it's recent (20 min by default). `handoff.require_authored: true` makes `PreModelSwitch` ask for confirmation when no written handoff exists.

### 2.5 Main-session autonomy

| Mode | Mechanism | When to use it |
|---|---|---|
| **`tr-claude`** (autopilot) | `scripts/tr_claude.py` runs `claude -p --input-format stream-json --output-format stream-json --permission-prompt-tool stdio`, classifies each request, then sends `set_model` / `apply_flag_settings` before passing it on. Tool permissions (`can_use_tool`) are asked in the terminal. | A real, automatic switch of the conversation's model and effort |
| **`delegate`** (default in regular `claude`) | The `UserPromptSubmit` hook tells Claude to run the task through a sub-agent with the `tr:tN` tag; the `PreToolUse(Agent)` hook routes that sub-agent to tier N's model/effort and attaches a handoff brief. | Keeping the full Claude Code interface |
| `pause` / `advise` | Recommends `/model` + `/effort` to the user | Manual control |

`tr-claude` switching policy (`autopilot.py`, unit-tested):
- upgrade immediately (quality first);
- downgrade only after `downgrade_streak` lighter requests **and** a context under `downgrade_max_context_tokens` (the prompt cache is tied to the model and effort);
- a neutral request ("ok", "thanks") changes nothing;
- before a model change, once at least `authored_handoff_min_prompts` exchanges have happened, the outgoing model writes the handoff (`handoff` skill). The `PreModelSwitch` hook writes the automatic handoff in every case.

---

## 3. Implementation

- `scripts/tr_hook.py`: single entry point for the hooks, **fail-open** (an error is logged to `.token-router/state/decisions.log.jsonl` and never blocks anything).
- `scripts/token_router/`: `classify.py` (classifier), `hooks.py` (handlers), `handoff.py` (documents), `transcript.py` (defensive transcript extraction), `config.py` (policy merge), `project.py` (detection), `state.py` (per-session state).
- `scripts/tr_claude.py` + `token_router/autopilot.py`: the `tr-claude` autopilot.
- `scripts/tr.py`: CLI used by the skills (`route`, `status`, `handoff-path`, `detect`, `profile-template`, `handoff-auto`, `install-launcher`).
- `config/policy.json`: the whole policy as data (tiers, patterns, bounds, thresholds), overridable by the profile.
- Python 3 standard library only, no dependencies.

---

## 4. Verifications, hypotheses and doubts

### Verified in practice (Claude Code 2.1.332, in this environment)
- `PreToolUse` with `updatedInput.model = "haiku"` on `Agent` → the sub-agent ran on `claude-haiku-5-5`. `updatedInput.effort = "medium"` was applied while the session was at `high` (sub-agent metadata).
- Aliases: `haiku` → `claude-haiku-5-5`, `sonnet` → `claude-sonnet-5-5`, `opus` → `claude-opus-5-5`.
- `PreModelSwitch` fires before `/model` with `from_model`, `to_model`, `context_tokens`, `estimated_cache_write_usd`, `transcript_path`. `PostModelSwitch` fires after, and its injected context was read by the new model (Opus opened the handoff document on its own).
- Full end-to-end scenario: a design prompt on Sonnet → `handoff` skill → written handoff in `.token-router/handoffs/` → request for `/model opus` + `/effort high` → stop.
- The `PreToolUse` input contains the session's effort (`effort.level`); the transcript holds `message.model` and `effort` for each assistant reply.
- `tr-claude` autopilot (real scenario): starts on Haiku/medium for a search → design request → handoff written by Haiku → automatic switch to Opus/high (`set_model` + `apply_flag_settings`) → automatic `PreModelSwitch` handoff → Opus reads the documents and answers; "merci" triggers no switch.
- `delegate` mode (real scenario, regular `claude` on Sonnet): the design request is handed to `token-router:architect` with `tr:t4` and runs on Opus 5.5 / high, with no intervention.
- `claude plugin validate` passes. Installation via `claude plugin marketplace add` + `claude plugin install` works.

### Hypotheses
- **The project description** is supplied by the profile (the request's placeholder wasn't filled in).
- **The transcript format** is not a documented API: extraction is defensive, and if the format changes, the handoff documents lose some detail but the hooks keep working.
- **Classifier thresholds and patterns** (FR/EN) are a reasoned starting point, not a measurement. The doc insists on evaluating on your own workload: adjust `policy.json` or the profile based on `decisions.log.jsonl`.
- **The `stream-json` control protocol** (`set_model`, `apply_flag_settings`, `can_use_tool`, `interrupt`) is the Agent SDK's. It is used directly here and isn't documented as a stable public API: a Claude Code update may require adapting `tr_claude.py`.
- `permissionDecision: "allow"` on `Agent` is needed for `updatedInput` to be applied without auto mode refusing it. Launching a sub-agent isn't dangerous in itself: the sub-agent's tools stay subject to the usual permissions.

### Doubts
- **`fable` alias**: on the test account, `/model fable` resolved to Opus 5.5 (the model may not be available on that account). If Fable 5.2 isn't available, set `"policy": {"limits": {"max_model": "opus"}}` in the profile: T6 is then capped at T5 (Opus xhigh).
- **Aliases depend on the provider** (Bedrock/Vertex/Foundry): the `opus`/`sonnet`/`haiku` aliases may point to other versions.
- **Cache cost of a model switch**: the *cost-intelligence* page doesn't quantify the effect of a model switch on the cache (only effort/system/tools). The `PreModelSwitch` hook therefore reports Claude Code's own estimate (`estimated_cache_write_usd`).
- **`PreModelSwitch` timeout**: if the hook doesn't respond within its timeout (25 s configured), Claude Code **blocks** the switch. The handoff generation reads at most ~4 MB of transcript and three git commands at 3 s each; on a very large transcript, lower `handoff.max_transcript_bytes`.
- **Benchmark numbers** come from Anthropic's internal measurements as cited on the page, "indicative, not guarantees".
