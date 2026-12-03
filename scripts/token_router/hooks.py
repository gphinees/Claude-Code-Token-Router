"""Hook handlers. Each returns a dict to print as JSON on stdout, or None.

Contract (Claude Code hooks, verified on 2.1.332):
  SessionStart / UserPromptSubmit / PostModelSwitch -> hookSpecificOutput.additionalContext
  PreToolUse(Agent) -> hookSpecificOutput.updatedInput (full tool_input, with model/effort)
  PreModelSwitch    -> runs before the switch; may answer permissionDecision ask/deny.
"""
import json
import os

from . import classify as clf
from . import config as cfg
from . import handoff as ho
from . import project as proj
from . import savers
from . import state as st
from . import transcript as tr

TAG = "[token-router]"


def _ctx(event, text):
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text[:9500]}}


def _label(policy, alias_or_id):
    alias = cfg.alias_for(policy, alias_or_id)
    return policy["models"][alias]["label"] if alias else (alias_or_id or "modèle inconnu")


def _settings_model(cwd):
    root = cfg.project_dir(cwd)
    for path in (os.path.join(root, ".claude", "settings.local.json"), os.path.join(root, ".claude", "settings.json"),
                 os.path.join(os.path.expanduser("~"), ".claude", "settings.json")):
        try:
            with open(path, encoding="utf-8") as fh:
                model = json.load(fh).get("model")
            if model:
                return model
        except (OSError, ValueError, AttributeError):
            continue
    return None


def _current_main(policy, data, state):
    """Best effort: (model, effort, context_tokens) of the main session."""
    facts = tr.summarize(data.get("transcript_path"), 400000)
    model = (facts.get("model") or state.get("main_model") or os.environ.get("ANTHROPIC_MODEL")
             or _settings_model(data.get("cwd")))
    effort = (facts.get("effort") or state.get("main_effort")
              or os.environ.get("CLAUDE_CODE_EFFORT_LEVEL"))
    if not effort and model and cfg.alias_for(policy, model):
        effort = policy["models"][cfg.alias_for(policy, model)].get("default_effort")
    return model, effort, facts.get("context_tokens")


# --------------------------------------------------------------------------- SessionStart
def session_start(data, policy):
    cwd = data.get("cwd")
    state = st.load(data.get("session_id"), cwd)
    state["transcript_path"] = data.get("transcript_path")
    if data.get("model"):
        state["main_model"] = data["model"]
    st.save(state, cwd)

    profile = policy.get("_profile") or {}
    proj_info = profile.get("project", {})
    if proj_info.get("description"):
        desc = proj_info["description"][:400]
        if proj_info.get("stack"):
            desc += " | stack : " + ", ".join(proj_info["stack"])[:200]
        if proj_info.get("constraints"):
            desc += " | contraintes : " + "; ".join(proj_info["constraints"])[:300]
        profile_hint = ""
    else:
        desc = proj.one_line(proj.detect(cfg.project_dir(cwd)))
        profile_hint = (" Aucun profil projet (.claude/token-router.json) : propose une fois à l'utilisateur "
                        "/token-router:setup-profile pour fiabiliser le routage.")
    lines = [
        "%s Routage automatique actif (qualité d'abord, puis tokens). Projet : %s.%s" % (TAG, desc, profile_hint),
        "Chaque appel Agent reçoit automatiquement modèle + effort selon la tâche ; ne fixe `model`/`effort` "
        "toi-même que pour une raison précise liée au projet. Sous-agents dédiés : token-router:scout (recherche/lecture), "
        "token-router:verifier (lancer tests/lint et rapporter), token-router:implementer (code bien spécifié), "
        "token-router:architect (conception, lecture seule), token-router:reviewer (revue critique), "
        "token-router:deep-solver (problème très difficile ou très long). Le modèle de la session principale ne peut être "
        "changé que par l'utilisateur (/model, /effort) : suis les recommandations [token-router] quand elles apparaissent.",
    ]
    sv = policy.get("savers", {})
    big = sv.get("project_map", True) and sum(1 for _ in savers._sources(cfg.project_dir(cwd), limit=sv.get("map_min_files", 300))) >= sv.get("map_min_files", 300)
    if big:
        try:
            if savers.map_is_stale(cwd):
                savers.build_map(cwd)
            lines.append("Carte du projet (une ligne par fichier : fonctions, classes, numéros de ligne) : .token-router/map.md. "
                         "Pour localiser du code, cherche d'abord dedans avec Grep (mots-clés du sujet) au lieu d'explorer le dépôt ; "
                         "ne la lis pas en entier. Ouvre ensuite directement le fichier à la bonne ligne.")
        except OSError:
            pass
    if sv.get("memory", True):
        mem = savers.memory_tail(cwd)
        if mem:
            lines.append("Mémoire du projet (décisions des sessions précédentes, complète dans .token-router/memory.md) :\n" + mem)
    if sv.get("terse", False):
        lines.append("Style télégraphique (prose seulement ; code, commandes et messages d'erreur restent exacts et complets) : "
                     "pas de politesse, de préambule, de reformulation ni de récapitulatif ; phrases courtes sans articles inutiles, "
                     "listes plutôt que paragraphes ; 1 à 3 lignes pour une réponse simple ; ne décris pas ce que tu vas faire, fais-le. "
                     "Développe uniquement si l'utilisateur le demande.")
    if data.get("source") in ("resume", "compact"):
        latest = ho.latest_authored(policy, cwd) or ho.latest_any(policy, cwd)
        if latest:
            lines.append("Dernier document de passation : %s (lis-le si le contexte te manque)." % os.path.relpath(latest, cfg.project_dir(cwd)))
    return _ctx("SessionStart", "\n".join(lines))


# --------------------------------------------------------------------------- UserPromptSubmit
def user_prompt(data, policy):
    cwd = data.get("cwd")
    state = st.load(data.get("session_id"), cwd)
    state["transcript_path"] = data.get("transcript_path")
    state["prompt_count"] = state.get("prompt_count", 0) + 1
    prompt = data.get("prompt") or ""
    if prompt.strip().startswith("/"):
        st.save(state, cwd)
        return None

    lt = state.get("last_test") or {}
    failed = bool(lt.get("failed")) and lt.get("ts", 0) > state.get("last_prompt_ts", 0)
    state["last_prompt_ts"] = __import__("time").time()
    d = clf.classify(prompt, policy, previous_tier=state.get("last_tier"), failed=failed)
    if d.get("off") or d.get("neutral"):
        st.save(state, cwd)
        return None

    cur_model, cur_effort, ctx_tokens = _current_main(policy, data, state)
    cur_rank = cfg.model_rank(policy, cur_model)
    rec_rank = cfg.model_rank(policy, d["model"])
    ms = policy.get("main_session", {})
    hist = state.setdefault("history", [])
    hist.append({"tier": d["tier"], "model": d["model"], "effort": d["effort"], "cur": cur_model})
    del hist[:-20]
    state["last_tier"] = d["tier"]
    state["last_decision"] = d
    st.log_event("prompt", {"prompt_head": prompt[:60], "tier": d["tier"], "model": d["model"], "effort": d["effort"],
                            "current_model": cur_model, "current_effort": cur_effort,
                            "reasons": d["reasons"]}, cwd)

    if os.environ.get("TOKEN_ROUTER_DRIVER") == "1":
        # tr-claude autopilot already switched model/effort before sending this prompt.
        st.save(state, cwd)
        return None

    rec = "%s, effort %s" % (_label(policy, d["model"]), d["effort"])
    head = "%s Tâche classée T%d « %s » (%s). Recommandé : %s." % (TAG, d["tier"], d["tier_name"], "; ".join(d["reasons"]), rec)
    cur = "Session actuelle : %s, effort %s." % (_label(policy, cur_model), cur_effort or "?")
    mode = ms.get("on_upgrade", "delegate")
    key = "%s/%s" % (d["model"], d["effort"])
    recently = (mode != "delegate" and state.get("last_suggestion") == key
                and state["prompt_count"] - state.get("last_suggestion_at", 0) < ms.get("repeat_after_prompts", 4))
    er_rec, er_cur = clf.effort_rank(d["effort"]), clf.effort_rank(cur_effort)
    upgrade = cur_rank is None or rec_rank > cur_rank
    effort_gap = (not upgrade and rec_rank == cur_rank and er_rec is not None and er_cur is not None and er_rec > er_cur)
    out = None

    if mode == "delegate" and cur_rank is None and ms.get("delegate_down", False):
        # First prompt of a session: the transcript does not say which model runs yet, but Claude knows.
        out = " ".join([head, _delegate_unknown_text(policy, d)])
    elif mode == "delegate" and (upgrade or (effort_gap and d["tier"] >= ms.get("delegate_effort_gap_min_tier", 4))):
        out = " ".join([head, cur, _delegate_text(policy, d, False)])
    elif upgrade:
        if not recently:
            cmd = "`/model %s` puis `/effort %s`" % (d["model"], d["effort"])
            if mode == "pause":
                cond = ("" if cur_rank is not None else
                        "Modèle actuel inconnu du plugin : si tu es déjà %s ou plus capable, ignore ce qui suit et traite la demande ; sinon, " % _label(policy, d["model"]))
                body = cond + ("Qualité prioritaire : AVANT de commencer, (1) rédige la passation avec le skill "
                        "token-router:handoff (court si la session vient de commencer), (2) demande à l'utilisateur "
                        "d'exécuter %s puis d'écrire « continue », et arrête ton tour là. Même si la passation échoue, ne fais pas "
                        "le travail sur le modèle actuel, sauf si l'utilisateur dit vouloir rester dessus (alors fais-le "
                        "normalement). Un document de passation automatique sera de toute façon écrit au moment du /model." % cmd)
            else:
                body = "Signale en une ligne à l'utilisateur que %s est recommandé, puis traite la demande." % cmd
            out = " ".join([head, cur, body])
            state["last_suggestion"], state["last_suggestion_at"] = key, state["prompt_count"]
    elif effort_gap:
        if mode != "delegate" and ms.get("suggest_effort_changes", True) and not recently:
            out = " ".join([head, cur, "Même modèle, effort insuffisant : signale en une ligne à l'utilisateur "
                            "que `/effort %s` est recommandé (pas de passation nécessaire), puis traite la demande." % d["effort"]])
            state["last_suggestion"], state["last_suggestion_at"] = key, state["prompt_count"]
    elif rec_rank < cur_rank:
        # Current model is stronger than needed: delegation keeps the cache and costs less.
        parts = []
        if mode == "delegate" and ms.get("delegate_down", False):
            # Head-to-head benchmark: in regular claude the main model is ~100 % of the bill, so cheaper
            # work must leave the main session to save anything.
            agent = ("token-router:scout" if d["kind"] == "explore" else
                     "token-router:implementer" if d["kind"] in ("tests", "docs", "routine-code") else "general-purpose")
            parts.append("Mode économie : ne fais pas cette tâche toi-même. Délègue-la entièrement via l'outil Agent "
                         "(subagent_type %s) avec un brief autonome (objectif, fichiers, contraintes, critère de fin, "
                         "lancer les tests s'il y en a) terminé par `tr:t%d` ; le hook l'exécutera sur %s / %s. "
                         "Ensuite, réponds en une ou deux phrases à partir de son rapport. Si le sous-agent échoue, "
                         "reprends la tâche toi-même." % (agent, d["tier"], _label(policy, d["model"]), d["effort"]))
        elif d["tier"] <= ms.get("delegate_hint_max_tier", 1):
            agent = "token-router:verifier" if d["kind"] == "tests" else "token-router:scout"
            parts.append("Tâche légère : si elle demande plusieurs lectures ou recherches, délègue-la à %s (Haiku) "
                         "au lieu de la faire ici." % agent)
        dg = ms.get("downgrade", {})
        streak = dg.get("streak", 3)
        recent = hist[-streak:]
        if (mode != "delegate" and dg.get("enabled") and len(recent) >= streak and cur_rank is not None
                and all(cur_rank - cfg.model_rank(policy, h["model"]) >= dg.get("min_rank_gap", 2) for h in recent)
                and (ctx_tokens or 0) <= dg.get("max_context_tokens", 60000) and not recently):
            parts.append("Les %d dernières demandes ne nécessitent pas %s : propose (une ligne) `/model %s` + `/effort %s` "
                         "pour économiser des tokens (la passation sera générée automatiquement)."
                         % (streak, _label(policy, cur_model), d["model"], d["effort"]))
            state["last_suggestion"], state["last_suggestion_at"] = key, state["prompt_count"]
        if parts:
            out = " ".join([head, cur] + parts)

    st.save(state, cwd)
    return _ctx("UserPromptSubmit", out) if out else None


def _delegate_text(policy, d, unknown_model):
    """Autonomous mode inside the normal TUI: run the task through a sub-agent at the right level."""
    if d["tier"] >= 6:
        agent = "token-router:deep-solver"
    elif d["kind"] == "review":
        agent = "token-router:reviewer"
    elif d["kind"] == "design":
        agent = "token-router:architect (conception, lecture seule ; puis implémente via general-purpose si on te demande aussi le code)"
    else:
        agent = "general-purpose"
    cond = ("Modèle actuel inconnu du plugin : si tu es déjà %s ou plus capable avec un effort suffisant, ignore ce qui suit. "
            % _label(policy, d["model"])) if unknown_model else ""
    return cond + (
        "Mode autonome : ne demande rien à l'utilisateur. Exécute cette demande via un sous-agent au bon niveau : appelle "
        "l'outil Agent avec subagent_type %s et un brief autonome (objectif, contexte utile de la conversation, fichiers "
        "concernés, contraintes du projet, critère de fin). Termine le brief par la balise `tr:t%d` : le hook fixera "
        "%s / effort %s et joindra un document de passation. Ensuite vérifie le résultat et réponds à l'utilisateur. "
        "Ne fais toi-même que les lectures rapides nécessaires au brief."
        % (agent, d["tier"], _label(policy, d["model"]), d["effort"]))


def _delegate_unknown_text(policy, d):
    agent = ("token-router:scout" if d["kind"] == "explore" else
             "token-router:implementer" if d["kind"] in ("tests", "docs", "routine-code") else "general-purpose")
    return ("Modèle recommandé : %s / %s. Le plugin ne connaît pas encore ton modèle ; toi oui. "
            "(a) Si tu es un modèle PLUS cher que %s : mode économie, ne fais pas la tâche toi-même, délègue-la "
            "entièrement via l'outil Agent (subagent_type %s) avec un brief autonome (objectif, fichiers, contraintes, "
            "critère de fin, lancer les tests s'il y en a) terminé par `tr:t%d`, puis réponds brièvement à partir du "
            "rapport ; reprends toi-même si le sous-agent échoue. (b) Si tu es MOINS capable : délègue de la même façon "
            "(le hook choisira le modèle supérieur). (c) Si tu es ce modèle : fais la tâche normalement."
            % (_label(policy, d["model"]), d["effort"], _label(policy, d["model"]), agent, d["tier"]))


# --------------------------------------------------------------------------- PreToolUse(Agent)
def pre_agent(data, policy):
    cwd = data.get("cwd")
    ti = dict(data.get("tool_input") or {})
    sub = policy.get("subagents", {})
    stype = ti.get("subagent_type") or "general-purpose"
    if not sub.get("route", True) or stype in sub.get("skip_types", ["fork"]):
        return None
    state = st.load(data.get("session_id"), cwd)
    if isinstance(data.get("effort"), dict) and data["effort"].get("level"):
        state["main_effort"] = data["effort"]["level"]

    text = "%s\n%s" % (ti.get("description", ""), ti.get("prompt", ""))
    d = clf.classify(text, policy, context="subagent")
    if d.get("off"):
        return None
    plugin = sub.get("plugin_agents", {}).get(stype)
    if plugin:
        lo = int(plugin["tier"])
        hi = lo + int(plugin.get("max_escalation", 0))
        tier_id = max(lo, min(d["tier"], hi))
    else:
        tier_id = max(d["tier"], int(sub.get("builtin_floors", {}).get(stype, 0)))
    tier_id = min(tier_id, cfg.max_tier_for_model(policy, policy.get("limits", {}).get("max_model", "fable")))
    # Escalate strategy: a sub-agent never runs on a model more expensive than the session unless a
    # failure was verified (benchmark: Opus sub-agents spawned by a Haiku session made up ~90 % of the bill).
    capped_note = None
    if policy.get("strategy", "escalate") == "escalate":
        main_alias = cfg.alias_for(policy, _current_main(policy, data, state)[0])
        lt = state.get("last_test") or {}
        router_requested = any("tr:t" in r for r in d.get("reasons", []))  # delegation asked by the router itself
        if main_alias and not lt.get("failed") and not router_requested:
            cap = cfg.max_tier_for_model(policy, main_alias)
            if tier_id > cap:
                capped_note = "plafonné au modèle de la session (%s) : pas de montée sans échec vérifié" % main_alias
                tier_id = cap
    t = cfg.tier(policy, tier_id)
    model, effort = d.get("forced_model") or t["model"], d.get("forced_effort") or t["effort"]
    reasons = list(d["reasons"])
    if tier_id != d["tier"]:
        reasons.append("bornes de l'agent %s : T%d" % (stype, tier_id))
    if capped_note:
        reasons.append(capped_note)

    explicit = ti.get("model")
    if explicit and sub.get("respect_explicit_model", True):
        ex_rank = cfg.model_rank(policy, explicit)
        risky = any("risque" in r or "profil projet" in r for r in d["reasons"])
        if ex_rank is not None and ex_rank < cfg.model_rank(policy, model) and risky:
            reasons.append("modèle explicite %s relevé (garde-fou qualité)" % explicit)
        else:
            model = cfg.alias_for(policy, explicit) or explicit
            reasons.append("modèle explicite conservé : %s" % explicit)
    if ti.get("effort"):
        effort = ti["effort"]
        reasons.append("effort explicite conservé : %s" % effort)

    decision = dict(d, tier=tier_id, model=model, effort=effort,
                    model_id=policy["models"].get(model, {}).get("id", model), reasons=reasons)
    ti["model"], ti["effort"] = model, effort

    main_model, _eff, _ctx_tokens = _current_main(policy, data, state)
    if sub.get("handoff", True) and cfg.model_rank(policy, main_model) != cfg.model_rank(policy, model) and ti.get("prompt"):
        try:
            path = ho.subagent_brief(policy, data.get("transcript_path"), ti, decision, main_model, cwd)
            rel = os.path.relpath(path, cfg.project_dir(cwd))
            ti["prompt"] = ti["prompt"].rstrip() + (
                "\n\n---\n%s Contexte de passation de la session principale (modèle différent du tien) : `%s`. "
                "Lis-le seulement si la mission ci-dessus ne suffit pas." % (TAG, rel))
        except OSError:
            pass

    st.log_event("subagent", {"type": stype, "model": model, "effort": effort, "tier": tier_id,
                              "main_model": main_model, "reasons": reasons}, cwd)
    st.save(state, cwd)
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "allow",
        "permissionDecisionReason": "%s %s → %s / effort %s (T%d)" % (TAG, stype, model, effort, tier_id),
        "updatedInput": ti,
    }}


# --------------------------------------------------------------------------- PreModelSwitch
def pre_model_switch(data, policy):
    cwd = data.get("cwd")
    state = st.load(data.get("session_id"), cwd)
    last = state.get("last_decision") or {}
    recommended = cfg.model_rank(policy, last.get("model")) == cfg.model_rank(policy, data.get("to_model"))
    reason = "changement demandé (%s)" % (data.get("source") or "?")
    if recommended:
        reason += " — conforme à la recommandation token-router (T%s « %s »)" % (last.get("tier"), last.get("tier_name"))
    extra = None
    if data.get("estimated_cache_write_usd") is not None:
        extra = "_Coût estimé de réécriture du cache au changement : %.4f $ (%s tokens de contexte)._" % (
            float(data["estimated_cache_write_usd"]), data.get("context_tokens", "?"))
    path, _facts = ho.write_auto(policy, data.get("transcript_path"),
                                 {"title": "%s → %s" % (data.get("from_model"), data.get("to_model")),
                                  "from": data.get("from_model"), "to": data.get("to_model"), "reason": reason},
                                 cwd, extra=extra, kind="switch")
    state["latest_handoff"] = path
    state["pending_switch"] = {"from": data.get("from_model"), "to": data.get("to_model")}
    st.save(state, cwd)
    st.log_event("handoff", {"path": path, "from": data.get("from_model"), "to": data.get("to_model")}, cwd)

    if policy.get("handoff", {}).get("require_authored") and not ho.latest_authored(policy, cwd):
        return {"hookSpecificOutput": {
            "hookEventName": "PreModelSwitch",
            "permissionDecision": "ask",
            "permissionDecisionReason": ("%s Passation automatique écrite (%s), mais aucune passation rédigée récente. "
                                         "Confirmer quand même, ou annuler et demander « /token-router:handoff »."
                                         % (TAG, os.path.relpath(path, cfg.project_dir(cwd)))),
        }}
    return None


# --------------------------------------------------------------------------- PostModelSwitch
def post_model_switch(data, policy):
    cwd = data.get("cwd")
    state = st.load(data.get("session_id"), cwd)
    state["main_model"] = data.get("to_model")
    root = cfg.project_dir(cwd)
    auto = state.get("latest_handoff")
    authored = ho.latest_authored(policy, cwd)
    st.save(state, cwd)
    if data.get("source") == "resume":
        return None
    docs = [os.path.relpath(p, root) for p in (authored, auto) if p and os.path.exists(p)]
    if not docs:
        return None
    last = state.get("last_decision") or {}
    msg = ("%s La session passe de %s à %s. Documents de passation : %s. Lis-les avant de poursuivre "
           "(ils résument contexte, avancement et décisions), puis reprends le travail."
           % (TAG, data.get("from_model"), data.get("to_model"), ", ".join("`%s`" % d for d in docs)))
    if last.get("effort") and cfg.model_rank(policy, last.get("model")) == cfg.model_rank(policy, data.get("to_model")):
        msg += " Effort recommandé pour la tâche en cours : %s (rappelle `/effort %s` à l'utilisateur si ce n'est pas déjà fait)." % (last["effort"], last["effort"])
    return _ctx("PostModelSwitch", msg)


def pre_tool(data, policy):
    tool = data.get("tool_name")
    if tool in ("Agent", "Task"):
        return pre_agent(data, policy)
    if tool == "Bash" and policy.get("savers", {}).get("compact_output", True):
        ti = dict(data.get("tool_input") or {})
        original = ti.get("command", "")
        wrapped = savers.compact_command(original, os.path.join(cfg.PLUGIN_ROOT, "scripts", "tr_compact.py"))
        if wrapped:
            ti["command"] = wrapped
            out = {"hookEventName": "PreToolUse", "updatedInput": ti}
            # Allow the wrapped command only when the original one was already allowed by the user's rules
            # (or permissions are bypassed); otherwise the normal permission prompt applies.
            if data.get("permission_mode") == "bypassPermissions" or savers.user_allows(original, data.get("cwd")):
                out["permissionDecision"] = "allow"
                out["permissionDecisionReason"] = "%s sortie compactée de « %s » (commande déjà autorisée)" % (TAG, original[:60])
            return {"hookSpecificOutput": out}
    return None


def post_tool(data, policy):
    if data.get("tool_name") == "Bash":
        savers.record_test_result(data, data.get("cwd"))
    return None


def stop(data, policy):
    cwd = data.get("cwd")
    if policy.get("savers", {}).get("memory", True):
        savers.update_memory(data.get("transcript_path"), cwd)
    return None


HANDLERS = {
    "SessionStart": session_start,
    "UserPromptSubmit": user_prompt,
    "PreToolUse": pre_tool,
    "PostToolUse": post_tool,
    "PostToolUseFailure": post_tool,
    "Stop": stop,
    "PreModelSwitch": pre_model_switch,
    "PostModelSwitch": post_model_switch,
}
