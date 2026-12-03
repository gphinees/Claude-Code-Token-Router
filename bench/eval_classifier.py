#!/usr/bin/env python3
"""Classifier evaluation on bench/classifier_set.json (free, no model call).

Metrics: exact tier, within ±1, under-routing (predicted < label: quality risk),
over-routing (predicted > label: token waste), model-level agreement, neutral handling,
and hook latency (ms per call). Optional: --haiku compares a Haiku-based classifier
(real model calls, ~0.002 $ each).
"""
import json
import os
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from shiftwise_core import classify as clf  # noqa: E402
from shiftwise_core import config as cfg  # noqa: E402

HAIKU_PROMPT = """Classe la tâche de développement suivante dans un niveau de 0 à 6 et réponds uniquement par le chiffre (ou N si ce n'est pas une tâche) :
0 trivial (typo, renommage, formatage) ; 1 exploration (chercher, lire, résumer) ; 2 routine bien spécifiée et vérifiable (tests, champ, docs) ;
3 développement standard (fonctionnalité, bug) ; 4 complexe ou risqué (architecture, concurrence, sécurité, performance, revue) ;
5 critique (risques combinés, production, données irréversibles) ; 6 frontière (travail autonome de plusieurs heures, recherche approfondie, preuve).
Tâche : """


def model_of(policy, tier):
    return cfg.tier(policy, tier)["model"]


def haiku_tier(prompt):
    out = subprocess.run(["claude", "-p", HAIKU_PROMPT + prompt, "--model", "haiku", "--effort", "low",
                          "--output-format", "json", "--tools", "", "--no-session-persistence"],
                         capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    res = json.loads(out.stdout)
    txt = (res.get("result") or "").strip()
    return (None if txt.upper().startswith("N") else int(txt[0]) if txt[:1].isdigit() else 3), res.get("total_cost_usd", 0)


def evaluate(preds, items, policy):
    rows = [(p, lab) for p, (_t, lab) in zip(preds, items) if lab is not None]
    neutral = [(p, lab) for p, (_t, lab) in zip(preds, items) if lab is None]
    n = len(rows)
    exact = sum(p == lab for p, lab in rows)
    within1 = sum(p is not None and abs(p - lab) <= 1 for p, lab in rows)
    under = [(p, lab) for p, lab in rows if p is not None and p < lab]
    over = [(p, lab) for p, lab in rows if p is not None and p > lab]
    model_ok = sum(p is not None and model_of(policy, p) == model_of(policy, lab) for p, lab in rows)
    return {
        "n": n, "exact": round(exact / n, 3), "within_1": round(within1 / n, 3),
        "model_agreement": round(model_ok / n, 3),
        "under_routing": round(len(under) / n, 3), "over_routing": round(len(over) / n, 3),
        "severe_under (>=2 tiers)": sum(1 for p, lab in under if lab - p >= 2),
        "severe_over (>=2 tiers)": sum(1 for p, lab in over if p - lab >= 2),
        "neutral_correct": "%d/%d" % (sum(1 for p, _ in neutral if p is None), len(neutral)),
    }


def main():
    policy = cfg.load_policy("/nonexistent")
    items = json.load(open(os.path.join(HERE, "classifier_set.json"), encoding="utf-8"))["items"]
    preds, lat = [], []
    for text, _lab in items:
        t0 = time.perf_counter()
        d = clf.classify(text, policy)
        lat.append((time.perf_counter() - t0) * 1000)
        preds.append(None if d.get("neutral") else d["tier"])
    report = {"regex": evaluate(preds, items, policy),
              "classify_latency_ms": {"median": round(statistics.median(lat), 3), "max": round(max(lat), 3)}}
    errors = [{"prompt": t, "label": lab, "pred": p} for p, (t, lab) in zip(preds, items) if p != lab]
    report["regex_errors"] = errors

    # full hook process latency (python start + policy load + classify), the user-visible cost
    hook = os.path.join(ROOT, "scripts", "hook.py")
    times = []
    for text, _ in items[:15]:
        payload = json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": "bench", "cwd": "/tmp", "prompt": text})
        t0 = time.perf_counter()
        subprocess.run([sys.executable, hook], input=payload, capture_output=True, text=True,
                       env=dict(os.environ, CLAUDE_PROJECT_DIR="/tmp/trbench-latency"))
        times.append((time.perf_counter() - t0) * 1000)
    report["hook_process_latency_ms"] = {"median": round(statistics.median(times), 1), "max": round(max(times), 1)}

    if "--haiku" in sys.argv:
        hp, cost = [], 0.0
        for text, _ in items:
            t, c = haiku_tier(text)
            hp.append(t)
            cost += c or 0
        report["haiku"] = evaluate(hp, items, policy)
        report["haiku"]["cost_usd_total"] = round(cost, 4)
        report["haiku_errors"] = [{"prompt": t, "label": lab, "pred": p} for p, (t, lab) in zip(hp, items) if p != lab]
    out = os.path.join(HERE, "results", "classifier.json")
    json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in report.items() if not k.endswith("errors")}, ensure_ascii=False, indent=1))
    print("\nErreurs regex (%d) :" % len(errors))
    for e in errors:
        print("  label %-4s pred %-4s %s" % (e["label"], e["pred"], e["prompt"][:80]))


if __name__ == "__main__":
    main()
