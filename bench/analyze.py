#!/usr/bin/env python3
"""Aggregate bench/results/raw.jsonl (+ overhead, scenario, classifier) into bench/results/REPORT.md."""
import collections
import json
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
ORDER = ["haiku-medium", "haiku-medium+plugin", "sonnet-high", "sonnet-high+plugin", "opus-medium", "opus-high", "opus-xhigh",
         "routed", "routed-escalate", "routed-aggressive", "escalate-v12", "aggressive-v12", "better-model", "claude-model-router", "opus-high+plugin", "opus-high+plugin-v13", "opus-high+plugin-v13b", "autopilot-economy", "autopilot-balanced", "autopilot-economy+caveman", "autopilot-economy+rtk", "autopilot-economy+both", "delegate-sonnet"]


def load(name):
    path = os.path.join(RES, name)
    return [json.loads(l) for l in open(path, encoding="utf-8")] if os.path.exists(path) else []


def tokens(rec):
    t = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
    for u in (rec.get("model_usage") or {}).values():
        t["input"] += u.get("inputTokens") or 0
        t["output"] += u.get("outputTokens") or 0
        t["cache_read"] += u.get("cacheReadInputTokens") or 0
        t["cache_write"] += u.get("cacheCreationInputTokens") or 0
    t["total"] = sum(t.values())
    return t


def pct(a, b):
    return "%+.0f %%" % ((a / b - 1) * 100) if b else "n/a"


def main():
    allraw = load(os.environ.get("BENCH_RAW", "raw.jsonl"))
    # runs cut short by the account usage limit are measurement failures, not model failures
    limited = [r for r in allraw if ("limit" in (r.get("result_head") or "").lower() and r.get("is_error"))
               or "hit your" in (r.get("result_head") or "").lower()]
    raw = [r for r in allraw if r not in limited and (not r.get("is_error") or r.get("cost_usd"))]
    if os.environ.get("BENCH_EXCLUDE_TASKS"):
        raw = [r for r in raw if r["task"] not in os.environ["BENCH_EXCLUDE_TASKS"].split(",")]
    by_cfg = collections.defaultdict(list)
    by_task_cfg = collections.defaultdict(list)
    for r in raw:
        by_cfg[r["config"]].append(r)
        by_task_cfg[(r["task"], r["config"])].append(r)
    cfgs = [c for c in ORDER if c in by_cfg]
    tasks = sorted({r["task"] for r in raw})
    L = ["# Résultats du banc d'essai token-router", ""]
    L += ["Runs valides : %d (exclus : %d interrompus par la limite d'usage du compte) · dépense totale du banc : %.2f $ (prix catalogue)"
          % (len(raw), len(limited), sum(r["cost_usd"] or 0 for r in allraw)), ""]

    # 1. per config
    L += ["## 1. Par configuration (10 tâches × répétitions)", "",
          "| Config | Réussite | Coût moyen / tâche | Coût / tâche réussie | Tokens moyens / tâche | Tokens de sortie moyens | Durée moyenne |",
          "|---|---|---|---|---|---|---|"]
    summary = {}
    for c in cfgs:
        rs = by_cfg[c]
        succ = sum(r["success"] for r in rs)
        cost = sum(r["cost_usd"] or 0 for r in rs)
        tok = statistics.mean(tokens(r)["total"] for r in rs)
        out = statistics.mean(tokens(r)["output"] for r in rs)
        summary[c] = {"rate": succ / len(rs), "cost": cost / len(rs), "tok": tok, "out": out}
        L.append("| %s | %d/%d (%.0f %%) | %.3f $ | %.3f $ | %s | %s | %.0f s |" % (
            c, succ, len(rs), 100 * succ / len(rs), cost / len(rs), cost / succ if succ else float("nan"),
            "{:,}".format(int(tok)).replace(",", " "), "{:,}".format(int(out)).replace(",", " "),
            statistics.mean(r["duration_s"] for r in rs)))
    L.append("")

    # 2. per task matrix
    L += ["## 2. Réussite par tâche (réussites / essais) et coût moyen", "",
          "| Tâche | Tier visé | " + " | ".join(cfgs) + " | tier routé |", "|---|---|" + "---|" * len(cfgs) + "---|"]
    oracle_cost = 0.0
    oracle_rows = []
    for t in tasks:
        cells = []
        needed = next(r["needed_tier"] for r in raw if r["task"] == t)
        routed_tier = next((r["routed_tier"] for r in raw if r["task"] == t and r["routed_tier"] is not None), "")
        best = None
        for c in cfgs:
            rs = by_task_cfg.get((t, c), [])
            if not rs:
                cells.append("–")
                continue
            s = sum(r["success"] for r in rs)
            m = statistics.mean(r["cost_usd"] or 0 for r in rs)
            cells.append("%d/%d · %.3f $" % (s, len(rs), m))
            if c not in ("routed", "delegate-sonnet") and s == len(rs) and (best is None or m < best[1]):
                best = (c, m)
        if best:
            oracle_cost += best[1]
            oracle_rows.append((t, best[0]))
        L.append("| %s | T%s | %s | %s |" % (t, needed, " | ".join(cells), routed_tier))
    L.append("")
    L += ["**Oracle** (config fixe la moins chère qui réussit 100 % des essais, tâche par tâche) : "
          + ", ".join("%s → %s" % x for x in oracle_rows) + " ; coût moyen %.3f $ / tâche." % (oracle_cost / max(1, len(oracle_rows))), ""]

    # 3. savings of routing
    L += ["## 3. Économies du routage automatique", "", "| Comparé à | Coût | Tokens | Réussite (routé vs réf.) |", "|---|---|---|---|"]
    for ref in ("opus-high", "opus-medium", "sonnet-high", "haiku-medium"):
        for mine in ("routed", "delegate-sonnet"):
            if ref in summary and mine in summary:
                a, b = summary[mine], summary[ref]
                L.append("| %s vs %s | %s | %s | %.0f %% vs %.0f %% |" % (mine, ref, pct(a["cost"], b["cost"]), pct(a["tok"], b["tok"]),
                                                                    100 * a["rate"], 100 * b["rate"]))
    L.append("")

    # 4. fixed overhead
    ov = load("overhead.jsonl")
    if ov:
        L += ["## 4. Coût fixe d'une nouvelle session (« Réponds OK »)", "", "| Config | Coût | Remarque |", "|---|---|---|"]
        for r in ov:
            L.append("| %s | %.4f $ | %s |" % (r["config"], r["cost_usd"] or 0, (r["result_head"] or "")[:70].replace("\n", " ")))
        L.append("")

    # 5. scenario
    sc = load("scenario.jsonl")
    if sc:
        L += ["## 5. Conversation de 5 demandes (recherche → champ → bug → concurrence → « merci »)", "",
              "| Mode | Rep | Coût total | Réussite (t04,t05,t07) | Bascules | Passations |", "|---|---|---|---|---|---|"]
        for r in sc:
            L.append("| %s | %d | %.3f $ | %d/3 | %s | %d |" % (r["mode"], r["rep"], r["cost_usd"] or 0, r["passed"],
                     ", ".join("%s/%s" % tuple(s["to"]) for s in r["switches"]) or "–", len(r["handoffs"])))
        means = collections.defaultdict(list)
        for r in sc:
            means[r["mode"]].append(r["cost_usd"] or 0)
        L += ["", "Moyennes : " + " ; ".join("%s %.3f $" % (m, statistics.mean(v)) for m, v in means.items()), ""]

    # 6. classifier
    cl = os.path.join(RES, "classifier.json")
    if os.path.exists(cl):
        c = json.load(open(cl, encoding="utf-8"))
        L += ["## 6. Classifieur (60 demandes étiquetées)", "", "```json", json.dumps({k: v for k, v in c.items() if not k.endswith("errors")}, ensure_ascii=False, indent=1), "```", ""]

    with open(os.path.join(RES, os.environ.get("BENCH_REPORT", "REPORT.md")), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
