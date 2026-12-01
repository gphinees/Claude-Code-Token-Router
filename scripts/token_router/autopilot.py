"""Autopilot decision logic: when to switch the main session's model / effort.

Pure functions (unit-tested); the process driver lives in scripts/tr_claude.py.
Rules (quality first, then tokens):
  * upgrade (more capable model, or same model with more effort): switch now;
  * downgrade: only after `downgrade_streak` consecutive prompts that need less,
    and only while the context is small (a switch rewrites the prompt cache);
  * neutral prompts ("ok", "continue") never trigger a switch.
"""
from . import classify as clf
from . import config as cfg

DEFAULTS = {
    "downgrade_streak": 2,
    "downgrade_max_context_tokens": 90000,
    "authored_handoff_min_prompts": 3,
}


def settings(policy):
    return dict(DEFAULTS, **policy.get("autopilot", {}))


def plan(policy, current, decision, history, context_tokens):
    """current = {"model": alias, "effort": str}; history = list of past decisions (oldest first).

    Returns {"switch": bool, "model": alias, "effort": str, "direction": "up"|"down"|None,
             "model_change": bool, "reason": str}.
    """
    keep = {"switch": False, "model": current.get("model"), "effort": current.get("effort"),
            "direction": None, "model_change": False, "reason": ""}
    if decision.get("off") or decision.get("neutral"):
        keep["reason"] = "demande neutre : configuration conservée"
        return keep
    s = settings(policy)
    cur_rank = cfg.model_rank(policy, current.get("model"))
    rec_rank = cfg.model_rank(policy, decision["model"])
    cur_eff = clf.effort_rank(current.get("effort"))
    rec_eff = clf.effort_rank(decision["effort"])
    target = {"switch": True, "model": decision["model"], "effort": decision["effort"],
              "model_change": cur_rank != rec_rank}

    if cur_rank is None or rec_rank > cur_rank or (rec_rank == cur_rank and (cur_eff is None or rec_eff > cur_eff)):
        return dict(target, direction="up", reason="montée en capacité (qualité d'abord)")
    if rec_rank == cur_rank and rec_eff == cur_eff:
        keep["reason"] = "configuration déjà adaptée"
        return keep

    # Downgrade: hysteresis to protect the prompt cache.
    streak = int(s["downgrade_streak"])
    recent = [h for h in history[-streak:] if not h.get("neutral")]
    lower = [h for h in recent
             if (cfg.model_rank(policy, h["model"]), clf.effort_rank(h["effort"])) < (cur_rank, cur_eff)]
    if len(recent) >= streak and len(lower) == len(recent) and (context_tokens or 0) <= int(s["downgrade_max_context_tokens"]) \
            and _switch_pays(policy, current.get("model"), max(recent, key=lambda h: cfg.model_rank(policy, h["model"]))["model"], context_tokens, s):
        # go down to the most demanding of the recent needs, never below
        need = max(recent, key=lambda h: (cfg.model_rank(policy, h["model"]), clf.effort_rank(h["effort"])))
        return {"switch": True, "model": need["model"], "effort": need["effort"], "direction": "down",
                "model_change": cfg.model_rank(policy, need["model"]) != cur_rank,
                "reason": "%d demandes consécutives plus légères : économie de tokens" % streak}
    keep["reason"] = "baisse possible mais différée (cache de prompt, hystérésis)"
    return keep


def _switch_pays(policy, cur, target, ctx, s):
    """Break-even: a model switch rewrites the whole context into the new model's cache.
    Switch down only if the expected savings over the next turns exceed that rewrite."""
    m = policy["models"]
    a, b = m.get(cfg.alias_for(policy, cur) or "", {}), m.get(cfg.alias_for(policy, target) or "", {})
    if not a.get("price_cache_read") or not b.get("price_cache_read"):
        return True
    ctx = ctx or 0
    rewrite = ctx * b["price_cache_write"] / 1e6
    per_turn = (ctx * (a["price_cache_read"] - b["price_cache_read"])
                + int(s.get("avg_output_tokens", 2500)) * (a["price_output"] - b["price_output"])) / 1e6
    return per_turn * int(s.get("downgrade_expected_turns", 4)) > rewrite


def wants_authored_handoff(policy, plan_result, prompts_so_far):
    """Ask the outgoing model for a written handoff only once there is real work to hand over
    (the automatic document from PreModelSwitch is written in every case)."""
    s = settings(policy)
    return bool(plan_result.get("switch") and plan_result.get("model_change")
                and prompts_so_far >= int(s["authored_handoff_min_prompts"]))


# ----------------------------------------------------------------- per-project learning
def _learning_path(cwd=None):
    import os
    d = os.path.join(cfg.project_dir(cwd), ".token-router")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "learning.json")


def record_outcome(kind, start_tier, final_tier, ok, cwd=None, keep=20):
    import json
    path = _learning_path(cwd)
    try:
        data = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data.setdefault(kind or "unknown", []).append({"start": start_tier, "final": final_tier, "ok": bool(ok)})
    data[kind or "unknown"] = data[kind or "unknown"][-keep:]
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)


def learned_start(policy, kind, start_tier, cwd=None, window=6):
    """Adjust the start tier from this project's history for this kind of task.
    >= 2 escalations in the last `window` -> start one rung higher; `window` clean successes -> one rung lower."""
    import json
    try:
        hist = json.load(open(_learning_path(cwd), encoding="utf-8")).get(kind or "unknown", [])[-window:]
    except (OSError, ValueError):
        return start_tier, None
    if len(hist) >= 2 and sum(1 for h in hist if h["final"] > h["start"] or not h["ok"]) >= 2:
        return clf.next_rung(policy, start_tier), "historique du projet : %s a souvent dû monter → départ un cran plus haut" % kind
    ladder = policy.get("escalation_ladder", [0, 1, 2, 4, 5, 6])
    if len(hist) >= window and all(h["ok"] and h["final"] == h["start"] for h in hist) and start_tier in ladder and ladder.index(start_tier) > 1:
        return ladder[ladder.index(start_tier) - 1], "historique du projet : %d réussites sans montée → départ un cran plus bas" % window
    return start_tier, None
