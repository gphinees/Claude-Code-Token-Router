#!/usr/bin/env python3
"""Multi-turn scenario: one conversation of 5 requests on the fixture.

Compares tr-claude (automatic main-session switches) with fixed-model sessions.
Measures total cost, switches, and grades the cumulative result (t04, t05, t07).
  python3 bench/scenario.py --modes autopilot,opus-high,sonnet-high --reps 2
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import run as bench  # noqa: E402

TASKS = bench.load_tasks()
SEQUENCE = [TASKS["t02"]["prompt"], TASKS["t04"]["prompt"], TASKS["t05"]["prompt"], TASKS["t07"]["prompt"], "merci"]
GRADED = ["t04", "t05", "t07"]


def fresh_workdir(root):
    work = tempfile.mkdtemp(dir=root)
    shutil.copytree(os.path.join(HERE, "fixture"), work, dirs_exist_ok=True)
    subprocess.run("git init -q && git add -A && git -c user.name=b -c user.email=b@b commit -qm init", shell=True, cwd=work)
    return work


def run_fixed(model, effort, work):
    cmd = ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
           "--model", model, "--effort", effort, "--permission-mode", "acceptEdits",
           "--allowedTools", *bench.SAFE_TOOLS, "--max-budget-usd", "8"]
    p = subprocess.Popen(cmd, cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    last = {}
    for prompt in SEQUENCE:
        p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": prompt}}) + "\n")
        p.stdin.flush()
        for line in p.stdout:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") == "result":
                last = ev
                break
    p.stdin.close()
    p.wait(timeout=120)
    return {"cost_usd": last.get("total_cost_usd"), "model_usage": last.get("modelUsage"), "switches": []}


def run_autopilot(work):
    summary = os.path.join(work, ".tr-summary.json")
    env = dict(os.environ, TR_CLAUDE_SUMMARY=summary)
    cmd = [sys.executable, os.path.join(ROOT, "scripts", "tr_claude.py"), "--yes-edits", "--",
           "--plugin-dir", ROOT, "--allowedTools", *bench.SAFE_TOOLS, "--max-budget-usd", "8"]
    subprocess.run(cmd, cwd=work, input="\n".join(SEQUENCE) + "\n", text=True, capture_output=True, env=env, timeout=3000)
    with open(summary, encoding="utf-8") as fh:
        data = json.load(fh)
    os.remove(summary)
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modes", default="autopilot,opus-high,sonnet-high")
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "scenario.jsonl"))
    a = ap.parse_args()
    root = tempfile.mkdtemp(prefix="trscen-")
    with open(a.out, "a", encoding="utf-8") as out:
        for rep in range(a.reps):
            for mode in a.modes.split(","):
                work = fresh_workdir(root)
                if mode == "autopilot":
                    res = run_autopilot(work)
                else:
                    m, e = mode.split("-")
                    res = run_fixed(m, e, work)
                grades = {t: bench.grade(TASKS[t], work, "")[0] for t in GRADED}
                handoffs = sorted(os.listdir(os.path.join(work, ".token-router", "handoffs"))) if os.path.isdir(os.path.join(work, ".token-router", "handoffs")) else []
                rec = dict(mode=mode, rep=rep, grades=grades, passed=sum(grades.values()), handoffs=handoffs, **res)
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                print("%-12s rep%d  $%.3f  passed %d/3  switches %s  handoffs %d" % (
                    mode, rep, rec["cost_usd"] or 0, rec["passed"],
                    [(s["to"][0], s["to"][1]) for s in rec["switches"]], len(handoffs)), flush=True)
                shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
