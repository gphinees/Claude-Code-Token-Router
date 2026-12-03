#!/usr/bin/env python3
"""Benchmark runner: real Claude Code runs on bench/fixture, graded by hidden tests.

  python3 bench/run.py --configs opus-high,routed --tasks t01,t05 --reps 1 --out bench/results/raw.jsonl

Each run: fresh copy of the fixture + git init, `claude -p` (JSON output), then the
hidden grader. One JSON line per run: config, task, model/effort used, cost, tokens,
turns, duration, success. Spends real usage: --max-budget-usd caps each run.
"""
import argparse
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from token_router import classify as clf  # noqa: E402
from token_router import config as cfg  # noqa: E402

CONFIGS = {
    # name: (model, effort, plugin_loaded)   model None = chosen by the classifier
    "haiku-medium": ("haiku", "medium", False),
    "sonnet-high": ("sonnet", "high", False),
    "opus-medium": ("opus", "medium", False),
    "opus-high": ("opus", "high", False),
    "opus-xhigh": ("opus", "xhigh", False),
    "fable-high": ("fable", "high", False),
    "routed": (None, None, True),            # = tr-claude for a one-request session
    "routed-escalate": (None, None, True),
    "routed-aggressive": (None, None, True),  # escalate, but everything up to T4 starts on Haiku
    "escalate-v12": (None, None, True),       # escalate + sub-agents capped at the session model
    "aggressive-v12": (None, None, True),     # aggressive start + sub-agent cap   # same, after the switch to the "escalate" strategy
    "delegate-sonnet": ("sonnet", "high", True),  # regular claude + plugin (delegate mode)
    # Competitors (main session on Opus high, as their authors assume): set up per work dir, see SETUP
    "better-model": ("opus", "high", False),
    "claude-model-router": ("opus", "high", False),
    "opus-high+plugin": ("opus", "high", True),
    "opus-high+plugin-v13": ("opus", "high", True),
    "opus-high+plugin-v13b": ("opus", "high", True),  # + first-prompt fix (model unknown -> both instructions)   # same, with delegate-down (whole cheap tasks leave Opus)        # token-router in regular claude, same main model as competitors
    # Full tr-claude runs (routing + local test verification + automatic escalation), v1.5
    "autopilot-economy": (None, None, True),
    "autopilot-balanced": (None, None, True),
    "autopilot-economy+caveman": (None, None, True),
    "autopilot-economy+rtk": (None, None, True),
    "autopilot-economy+both": (None, None, True),
    "haiku-medium+plugin": ("haiku", "medium", True),   # same model, plugin savers on (map, memory, concise)
    "sonnet-high+plugin": ("sonnet", "high", True),
    "sonnet-high+plugin-v14": ("sonnet", "high", True),  # after the cap/delegation conflict fix
}


# Least privilege: edits are auto-accepted inside the temporary work dir; Bash is limited
# to read-only inspection, python/pytest and git status/diff. Anything else is refused.
SAFE_TOOLS = ["Read", "Edit", "Write", "Glob", "Grep", "Agent", "Skill",
              "Bash(python3:*)", "Bash(python:*)", "Bash(pytest:*)", "Bash(ls:*)", "Bash(cat:*)",
              "Bash(head:*)", "Bash(tail:*)", "Bash(grep:*)", "Bash(find:*)", "Bash(wc:*)",
              "Bash(git status:*)", "Bash(git diff:*)", "Bash(git log:*)"]


FIXTURE = os.path.join(HERE, "fixture")
TASKS_FILE = "tasks.json"


COMPETITORS = os.environ.get("BENCH_COMPETITORS_DIR", "")


def _setup_better_model(work):
    subprocess.run(["node", os.path.join(COMPETITORS, "bm", "package", "bin", "better-model.js"), "init"],
                   cwd=work, capture_output=True, stdin=subprocess.DEVNULL, timeout=60)


def _setup_cmr(work):
    # claude-model-router injects this routing block into ~/.claude/CLAUDE.md; applied at project level here
    with open(os.path.join(COMPETITORS, "cmr_snippet.md"), encoding="utf-8") as fh:
        snippet = fh.read()
    with open(os.path.join(work, "CLAUDE.md"), "a", encoding="utf-8") as fh:
        fh.write(snippet + "\n")


SETUP = {"better-model": _setup_better_model, "claude-model-router": _setup_cmr}


def load_tasks():
    with open(os.path.join(HERE, TASKS_FILE), encoding="utf-8") as fh:
        return {t["id"]: t for t in json.load(fh)["tasks"]}


def grade(task, workdir, output):
    if task["grader"] == "output":
        ok = all(e.lower() in (output or "").lower() for e in task["expect"])
        return ok, "" if ok else "expected %s" % task["expect"]
    env = dict(os.environ, PYTHONPATH=os.path.join(HERE, "hidden"))
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "hidden", task["grader"])], cwd=workdir,
                           capture_output=True, text=True, timeout=120, env=env)
    except subprocess.TimeoutExpired:
        return False, "grader timeout"
    out = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0 and "PASS" in r.stdout, (out[-1] if out else "")[:200]


def run_autopilot(config, task, rep, budget, workroot):
    profile, _, extra = config.split("-", 1)[1].partition("+")
    savers_env = {"caveman": "terse", "rtk": "compact_output", "both": "terse,compact_output"}.get(extra, "")
    work = tempfile.mkdtemp(prefix="%s-%s-%d-" % (config, task["id"], rep), dir=workroot)
    shutil.copytree(FIXTURE, work, dirs_exist_ok=True)
    subprocess.run("git init -q && git add -A && git -c user.name=b -c user.email=b@b commit -qm init", shell=True, cwd=work)
    summary = os.path.join(workroot, "sum-%s-%s-%d.json" % (config, task["id"], rep))
    env = dict(os.environ, TR_CLAUDE_SUMMARY=summary, TOKEN_ROUTER_PROFILE=profile, TOKEN_ROUTER_SAVERS=savers_env)
    env.pop("TOKEN_ROUTER_DRIVER", None)
    cmd = [sys.executable, os.path.join(ROOT, "scripts", "tr_claude.py"), "--yes-edits", "--",
           "--plugin-dir", ROOT, "--allowedTools", *SAFE_TOOLS, "Bash(bash -o pipefail -c:*)", "--max-budget-usd", str(budget)]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=work, input=task["prompt"].replace("\n", " ") + "\n", text=True,
                           capture_output=True, env=env, timeout=2400)
        out = p.stdout
    except subprocess.TimeoutExpired:
        out = "timeout"
    data = {}
    if os.path.exists(summary):
        data = json.load(open(summary, encoding="utf-8"))
    ok, note = grade(task, work, out)
    usage = {mid: {k: u.get(k) for k in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens",
                                         "thinkingTokens", "costUSD")} for mid, u in (data.get("model_usage") or {}).items()}
    shutil.rmtree(work, ignore_errors=True)
    return {"config": config, "task": task["id"], "rep": rep, "needed_tier": task["needed_tier"], "model": "auto",
            "effort": profile, "plugin": True, "routed_tier": None, "success": ok, "grader_note": note,
            "is_error": not data, "cost_usd": data.get("cost_usd"), "num_turns": data.get("prompts"),
            "duration_s": round(time.time() - t0, 1), "model_usage": usage, "switches": data.get("switches"),
            "result_head": out[-300:]}


def run_one(config, task, rep, budget, workroot):
    if config.startswith("autopilot-"):
        return run_autopilot(config, task, rep, budget, workroot)
    model, effort, plugin = CONFIGS[config]
    decision = None
    if model is None:
        policy = cfg.load_policy("/nonexistent")
        if config == "routed":
            policy["strategy"] = "quality"  # v1.0 behaviour, kept comparable
        if config in ("routed-aggressive", "aggressive-v12"):
            policy["start_tiers"] = {"0": 0, "1": 1, "2": 1, "3": 1, "4": 1, "5": 2, "6": 4}
        decision = clf.classify(task["prompt"], policy)
        model, effort = decision["model"], decision["effort"]
    work = tempfile.mkdtemp(prefix="%s-%s-%d-" % (config, task["id"], rep), dir=workroot)
    shutil.copytree(FIXTURE, work, dirs_exist_ok=True)
    if config in SETUP:
        SETUP[config](work)
    subprocess.run("git init -q && git add -A && git -c user.name=b -c user.email=b@b commit -qm init", shell=True, cwd=work)
    cmd = ["claude", "-p", task["prompt"], "--output-format", "json", "--model", model, "--effort", effort,
           "--permission-mode", "acceptEdits", "--allowedTools", *SAFE_TOOLS,
           "--max-budget-usd", str(budget)]
    if plugin:
        cmd += ["--plugin-dir", ROOT]
    env = dict(os.environ)
    env.pop("TOKEN_ROUTER_DRIVER", None)
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=1200, stdin=subprocess.DEVNULL, env=env)
        res = json.loads(p.stdout) if p.stdout.strip().startswith("{") else {"is_error": True, "result": p.stdout[-300:] + p.stderr[-300:]}
    except subprocess.TimeoutExpired:
        res = {"is_error": True, "result": "timeout"}
    wall = time.time() - t0
    ok, note = grade(task, work, res.get("result"))
    usage = {}
    for mid, u in (res.get("modelUsage") or {}).items():
        usage[mid] = {k: u.get(k) for k in ("inputTokens", "outputTokens", "cacheReadInputTokens",
                                            "cacheCreationInputTokens", "thinkingTokens", "costUSD")}
    rec = {
        "config": config, "task": task["id"], "rep": rep, "needed_tier": task["needed_tier"],
        "model": model, "effort": effort, "plugin": plugin,
        "routed_tier": decision["tier"] if decision else None,
        "success": ok, "grader_note": note, "is_error": res.get("is_error", False),
        "cost_usd": res.get("total_cost_usd"), "num_turns": res.get("num_turns"),
        "duration_s": round(wall, 1), "model_usage": usage,
        "result_head": (res.get("result") or "")[:300],
    }
    shutil.rmtree(work, ignore_errors=True)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", required=True)
    ap.add_argument("--tasks", default="all")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--budget", type=float, default=4.0, help="max $ per run")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "raw.jsonl"))
    ap.add_argument("--suite", default="fixture", help="fixture | real | django (non-fixture suites need --fixture-dir)")
    ap.add_argument("--fixture-dir")
    a = ap.parse_args()
    global FIXTURE, TASKS_FILE
    if a.suite != "fixture":
        FIXTURE, TASKS_FILE = a.fixture_dir, "tasks_%s.json" % a.suite
    tasks = load_tasks()
    ids = list(tasks) if a.tasks == "all" else a.tasks.split(",")
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    workroot = tempfile.mkdtemp(prefix="trbench-")
    jobs = [(c, tasks[t], r) for r in range(a.reps) for c in a.configs.split(",") for t in ids]
    total = 0.0
    with cf.ThreadPoolExecutor(a.workers) as ex, open(a.out, "a", encoding="utf-8") as out:
        futs = {ex.submit(run_one, c, t, r, a.budget, workroot): (c, t["id"], r) for c, t, r in jobs}
        for f in cf.as_completed(futs):
            rec = f.result()
            total += rec["cost_usd"] or 0
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            print("%-16s %s  %-6s %-6s  %s  $%.3f  %ss  %s" % (rec["config"], rec["task"], rec["model"], rec["effort"],
                  "PASS" if rec["success"] else "FAIL", rec["cost_usd"] or 0, rec["duration_s"], rec["grader_note"][:60]), flush=True)
    print("TOTAL $%.2f for %d runs" % (total, len(jobs)))


if __name__ == "__main__":
    main()
