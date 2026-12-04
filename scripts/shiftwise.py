#!/usr/bin/env python3
"""shiftwise CLI, used by the plugin's skills (through Bash) and by humans.

  shiftwise.py route "<task text>"       explain the routing decision for a task
  shiftwise.py status                    current session: model, effort, last decisions
  shiftwise.py handoff-path              path for a new authored handoff + auto draft facts
  shiftwise.py handoff-auto              write an automatic handoff now
  shiftwise.py detect                    cheap stack detection (JSON)
  shiftwise.py profile-template          print the project profile template
  shiftwise.py install-launcher [dir]    install the `sw` autopilot launcher (default ~/.local/bin)
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shiftwise_core import classify as clf  # noqa: E402
from shiftwise_core import config as cfg  # noqa: E402
from shiftwise_core import handoff as ho  # noqa: E402
from shiftwise_core import project as proj  # noqa: E402
from shiftwise_core import state as st  # noqa: E402
from shiftwise_core import transcript as tr  # noqa: E402


def cmd_route(args, policy):
    text = " ".join(args).strip()
    if text == "-":
        text = sys.stdin.read()
    if not text:
        print("(aucune tâche fournie)")
        return
    # Same decision path as `sw`: referenced task documents + this project's learning.
    from shiftwise_core import autopilot as ap
    d = clf.classify_task(text, policy, cfg.project_dir())
    if not d.get("off") and not d.get("neutral") and not d.get("forced_model"):
        tier, why = ap.learned_start(policy, d.get("kind"), d["tier"], cfg.project_dir())
        if why:
            t = cfg.tier(policy, tier)
            d = dict(d, tier=tier, tier_name=t["name"], model=t["model"], effort=t["effort"], model_id=policy["models"][t["model"]]["id"],
                     reasons=d["reasons"] + [why])
    print("Profil    : %s (vérification %s)" % (policy.get("_active_profile"), "possible" if policy.get("_verifiable") else "impossible : pas de commande de tests"))
    if d.get("off"):
        print("tr:off : aucun routage.")
        return
    print("Tier      : T%d « %s »" % (d["tier"], d["tier_name"]))
    print("Modèle    : %s (%s)" % (policy["models"][d["model"]]["label"], d["model_id"]))
    print("Effort    : %s" % d["effort"])
    print("Confiance : %s" % d["confidence"])
    print("Raisons   :")
    for r in d["reasons"]:
        print("  - " + r)
    print("Fondement : " + d["why"])
    print("Commandes : /model %s  puis  /effort %s" % (d["model"], d["effort"]))


def cmd_status(_args, policy):
    state, ptr = st.current()
    if not state:
        print("Aucune session enregistrée dans ce projet.")
        return
    facts = tr.summarize(ptr.get("transcript_path"), 400000)
    print("Session        : %s" % state.get("session_id"))
    print("Modèle actuel  : %s" % (facts.get("model") or state.get("main_model") or "?"))
    print("Effort actuel  : %s" % (facts.get("effort") or state.get("main_effort") or "?"))
    print("Contexte       : %s tokens" % (facts.get("context_tokens") or "?"))
    last = state.get("last_decision") or {}
    if last:
        print("Dernière reco  : T%s %s / %s" % (last.get("tier"), last.get("model"), last.get("effort")))
    print("Dernière passation : %s" % (state.get("latest_handoff") or ho.latest_any(policy) or "aucune"))
    log = os.path.join(st.state_dir(), "decisions.log.jsonl")
    if os.path.exists(log):
        print("\n5 dernières décisions :")
        for line in open(log, encoding="utf-8").read().splitlines()[-5:]:
            e = json.loads(line)
            print("  %-9s %s / %s %s" % (e.get("event"), e.get("model", ""), e.get("effort", ""), e.get("type", "") or e.get("path", "")))


def cmd_handoff_path(_args, policy):
    """Everything the handoff skill needs, printed as Markdown (injected at skill load)."""
    _state, ptr = st.current()
    facts = tr.summarize(ptr.get("transcript_path"), policy.get("handoff", {}).get("max_transcript_bytes", 4000000))
    root = cfg.project_dir()
    print("**Chemin du document à écrire :** `%s`\n" % os.path.relpath(ho.authored_path(policy), root))
    print("**Faits extraits automatiquement du transcript :**\n")
    print("```json")
    print(json.dumps({
        "modele_actuel": facts.get("model"), "effort_actuel": facts.get("effort"),
        "contexte_tokens": facts.get("context_tokens"),
        "demandes": [p[:300] for p in facts["prompts"][:1] + facts["prompts"][-3:]],
        "fichiers_modifies": facts["files"][-25:], "decisions_detectees": facts["decisions"],
        "taches": facts["todos"], "commandes": facts["commands"],
    }, ensure_ascii=False, indent=1))
    print("```\n")
    print("**Gabarit :**\n")
    print(open(os.path.join(cfg.PLUGIN_ROOT, "templates", "handoff.md"), encoding="utf-8").read())


def cmd_handoff_auto(_args, policy):
    _state, ptr = st.current()
    path, _ = ho.write_auto(policy, ptr.get("transcript_path"),
                            {"title": "instantané manuel", "from": "?", "to": "?", "reason": "demande manuelle"},
                            kind="manual")
    print(path)


def cmd_detect(_args, _policy):
    info = proj.detect(cfg.project_dir())
    print(json.dumps(dict(info, profile_exists=os.path.exists(cfg.profile_path())), ensure_ascii=False, indent=1))


def cmd_install_launcher(args, _policy):
    """Write an executable `sw` wrapper (default ~/.local/bin) pointing at this plugin copy."""
    target_dir = os.path.expanduser(args[0]) if args else os.path.join(os.path.expanduser("~"), ".local", "bin")
    os.makedirs(target_dir, exist_ok=True)
    script = os.path.join(cfg.PLUGIN_ROOT, "scripts", "sw.py")
    if os.name == "nt":
        path = os.path.join(target_dir, "sw.cmd")
        content = '@echo off\r\npython "%s" %%*\r\n' % script
    else:
        path = os.path.join(target_dir, "sw")
        content = '#!/bin/sh\nexec python3 "%s" "$@"\n' % script
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    os.chmod(path, 0o755)
    on_path = target_dir in os.environ.get("PATH", "").split(os.pathsep)
    print("Lanceur installé : %s" % path)
    if not on_path:
        print("Attention : %s n'est pas dans le PATH (ajoute-le, ou lance le chemin complet)." % target_dir)


def cmd_profile_template(_args, _policy):
    print(open(os.path.join(cfg.PLUGIN_ROOT, "templates", "shiftwise.json"), encoding="utf-8").read())


def cmd_map(_args, _policy):
    from shiftwise_core import savers
    path, n = savers.build_map()
    print("Carte écrite : %s (%d fichiers)" % (os.path.relpath(path, cfg.project_dir()), n))


def cmd_audit(_args, _policy):
    from shiftwise_core import savers
    r = savers.audit()
    for f in r["files"]:
        print("CLAUDE.md : %s (~%d tokens par session)" % (f["path"], f["tokens_est"]))
    print("Serveurs MCP : %s" % (", ".join(r["mcp_servers"]) or "aucun"))
    print("Constats :")
    for x in r["findings"]:
        print("  - " + x)


def cmd_memory(_args, _policy):
    from shiftwise_core import savers
    print(savers.memory_tail(n=30, max_chars=6000) or "(mémoire vide)")


def cmd_report(_args, _policy):
    """Cumulated real savings of sw sessions in this project (from .shiftwise/state)."""
    log = os.path.join(st.state_dir(), "decisions.log.jsonl")
    rows = [json.loads(l) for l in open(log, encoding="utf-8")] if os.path.exists(log) else []
    rows = [r for r in rows if r.get("event") == "session-cost"]
    if not rows:
        print("Aucune session sw enregistrée dans ce projet.")
        return
    real = sum(r["cost_usd"] for r in rows)
    opus = sum(r["opus_equivalent_usd"] for r in rows)
    lo = 0.65 * opus
    print("Sessions : %d · coût réel %.3f $ · estimation sur Opus %.3f à %.3f $ · économie estimée %.0f à %.0f %%" % (
        len(rows), real, lo, opus, 100 * (1 - real / lo) if lo else 0, 100 * (1 - real / opus) if opus else 0))
    print("(fourchette, pas une mesure : mêmes tokens au tarif Opus 5.5, et jusqu'à −35 % de tokens pour Opus comme mesuré sur le banc."
          " Comparaison A/B réelle : rejouer le même lot avec bench/run.py.)")


COMMANDS = {
    "route": cmd_route, "status": cmd_status, "handoff-path": cmd_handoff_path,
    "handoff-auto": cmd_handoff_auto, "install-launcher": cmd_install_launcher, "map": cmd_map, "audit": cmd_audit, "memory": cmd_memory, "report": cmd_report, "detect": cmd_detect, "profile-template": cmd_profile_template,
}


def main(argv):
    if not argv or argv[0] not in COMMANDS:
        print(__doc__)
        return 1
    COMMANDS[argv[0]](argv[1:], cfg.load_policy())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
