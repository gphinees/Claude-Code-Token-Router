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
    if len(recent) >= streak and len(lower) == len(recent) and (context_tokens or 0) <= int(s["downgrade_max_context_tokens"]):
        # go down to the most demanding of the recent needs, never below
        need = max(recent, key=lambda h: (cfg.model_rank(policy, h["model"]), clf.effort_rank(h["effort"])))
        return {"switch": True, "model": need["model"], "effort": need["effort"], "direction": "down",
                "model_change": cfg.model_rank(policy, need["model"]) != cur_rank,
                "reason": "%d demandes consécutives plus légères : économie de tokens" % streak}
    keep["reason"] = "baisse possible mais différée (cache de prompt, hystérésis)"
    return keep


def wants_authored_handoff(policy, plan_result, prompts_so_far):
    """Ask the outgoing model for a written handoff only once there is real work to hand over
    (the automatic document from PreModelSwitch is written in every case)."""
    s = settings(policy)
    return bool(plan_result.get("switch") and plan_result.get("model_change")
                and prompts_so_far >= int(s["authored_handoff_min_prompts"]))
