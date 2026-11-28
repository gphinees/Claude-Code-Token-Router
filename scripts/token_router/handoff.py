"""Handoff documents ("documents de passation").

Two kinds:
  * auto     - written by the hooks from the transcript + git, always before a
               model switch (PreModelSwitch) and before a sub-agent runs on a
               model different from the main session's.
  * authored - written by the current model itself via the `handoff` skill
               (richer: intent, reasoning, open questions). The auto document
               links to the latest fresh authored one.
"""
import datetime
import glob
import os
import subprocess
import time

from . import config as cfg
from . import transcript as tr


def handoff_dir(policy, cwd=None):
    d = os.path.join(cfg.project_dir(cwd), policy.get("handoff", {}).get("dir", ".token-router/handoffs"))
    os.makedirs(d, exist_ok=True)
    return d


def _stamp():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def latest_authored(policy, cwd=None):
    """Most recent authored handoff younger than handoff.authored_fresh_minutes, else None."""
    files = sorted(glob.glob(os.path.join(handoff_dir(policy, cwd), "*-authored.md")), key=os.path.getmtime)
    if not files:
        return None
    fresh = policy.get("handoff", {}).get("authored_fresh_minutes", 20) * 60
    return files[-1] if time.time() - os.path.getmtime(files[-1]) <= fresh else None


def latest_any(policy, cwd=None):
    files = sorted(glob.glob(os.path.join(handoff_dir(policy, cwd), "*.md")), key=os.path.getmtime)
    files = [f for f in files if "subagent-" not in os.path.basename(f)]
    return files[-1] if files else None


def _git(cwd, *args):
    try:
        out = subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True, text=True, timeout=3)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _clip(text, n):
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _bullets(items, empty="_(aucun élément détecté)_"):
    items = [i for i in items if i]
    return "\n".join("- " + i for i in items) if items else empty


def _rel(path, root):
    try:
        rel = os.path.relpath(path, root)
    except ValueError:
        return path
    return path if rel.startswith("..") else rel


def render(policy, facts, header, root, extra=None):
    """Markdown handoff from transcript facts. `header` = dict(title, from, to, reason)."""
    prompts = facts.get("prompts", [])
    goal = _clip(prompts[0], 900) if prompts else "_(objectif initial introuvable dans le transcript)_"
    recent = [_clip(p, 300) for p in prompts[-4:]] if len(prompts) > 1 else []
    todos = facts.get("todos", [])
    done = [t["content"] for t in todos if t.get("status") == "completed"]
    doing = [t["content"] for t in todos if t.get("status") == "in_progress"]
    pending = [t["content"] for t in todos if t.get("status") not in ("completed", "in_progress")]
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    status = _git(root, "status", "--porcelain")
    log = _git(root, "log", "--oneline", "-5")
    authored = latest_authored(policy, root)

    lines = [
        "# Document de passation — %s" % header.get("title", "changement de modèle"),
        "",
        "| Champ | Valeur |",
        "|---|---|",
        "| Date | %s |" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "| Modèle sortant | %s |" % header.get("from", "?"),
        "| Modèle entrant | %s |" % header.get("to", "?"),
        "| Motif | %s |" % header.get("reason", "-"),
        "| Contexte (tokens) | %s |" % (facts.get("context_tokens") or "?"),
        "| Branche git | %s |" % (branch or "?"),
        "",
    ]
    if authored:
        lines += ["> **Passation rédigée par le modèle sortant :** `%s` — à lire en premier, ce document-ci la complète avec des faits extraits automatiquement." % _rel(authored, root), ""]
    if extra:
        lines += [extra, ""]
    lines += [
        "## 1. Objectif de la session", "", goal, "",
        "## 2. Demandes récentes de l'utilisateur", "", _bullets(recent), "",
        "## 3. État d'avancement", "",
        "**Terminé :**", _bullets(done), "",
        "**En cours :**", _bullets(doing), "",
        "**À faire :**", _bullets(pending), "",
        "## 4. Décisions prises (extraites des réponses)", "", _bullets(facts.get("decisions", [])), "",
        "## 5. Fichiers modifiés", "", _bullets(["`%s`" % _rel(f, root) for f in facts.get("files", [])[-25:]]), "",
        "## 6. Dernières commandes", "", _bullets(["`%s`" % c for c in facts.get("commands", [])]), "",
        "## 7. Sous-agents lancés", "", _bullets(facts.get("agents", [])), "",
        "## 8. Git", "",
        "```", status[:1500] or "(arbre propre ou git indisponible)", "```", "",
        "Derniers commits :", "```", log or "(aucun)", "```", "",
        "## 9. Dernière réponse du modèle sortant", "", "> " + _clip(facts.get("last_assistant", ""), 1500).replace("\n", "\n> "), "",
        "## 10. Consignes pour le modèle entrant", "",
        "1. Lis ce document (et la passation rédigée si elle est référencée) avant toute action.",
        "2. Vérifie l'état réel (git status, tests) : ce document est un instantané.",
        "3. Ne remets pas en cause les décisions listées sans raison explicite ; signale-les si tu n'es pas d'accord.",
        "4. Reprends à la première tâche « En cours » ou « À faire ».",
        "",
    ]
    return "\n".join(lines)


def write_auto(policy, transcript_path, header, cwd=None, extra=None, kind="switch"):
    root = cfg.project_dir(cwd)
    facts = tr.summarize(transcript_path, policy.get("handoff", {}).get("max_transcript_bytes", 4000000))
    doc = render(policy, facts, header, root, extra=extra)
    name = "%s-%s.md" % (_stamp(), kind)
    path = os.path.join(handoff_dir(policy, cwd), name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(doc)
    return path, facts


def subagent_brief(policy, transcript_path, tool_input, decision, main_model, cwd=None):
    """Short handoff for a sub-agent that runs on another model than the main session."""
    root = cfg.project_dir(cwd)
    facts = tr.summarize(transcript_path, 1500000)
    prompts = facts.get("prompts", [])
    authored = latest_authored(policy, cwd)
    lines = [
        "# Passation vers sous-agent — %s" % tool_input.get("subagent_type", "?"),
        "",
        "- Date : %s" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "- Session principale : %s → sous-agent : %s (effort %s)" % (main_model or "?", decision["model_id"], decision["effort"]),
        "- Motif du routage : %s" % "; ".join(decision.get("reasons", [])),
        "",
        "## Mission déléguée", "", "**%s**" % tool_input.get("description", ""), "",
        "## Contexte global de la session", "",
        "Objectif initial : " + (_clip(prompts[0], 600) if prompts else "?"), "",
        "Dernière demande : " + (_clip(prompts[-1], 400) if prompts else "?"), "",
        "## Décisions déjà prises", "", _bullets(facts.get("decisions", [])[-6:]), "",
        "## Fichiers déjà modifiés", "", _bullets(["`%s`" % _rel(f, root) for f in facts.get("files", [])[-15:]]), "",
    ]
    if authored:
        lines += ["Passation complète rédigée : `%s`" % _rel(authored, root), ""]
    name = "%s-subagent-%s.md" % (_stamp(), "".join(c for c in tool_input.get("subagent_type", "agent") if c.isalnum() or c in "-_"))
    path = os.path.join(handoff_dir(policy, cwd), name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return path


def authored_path(policy, cwd=None):
    return os.path.join(handoff_dir(policy, cwd), "%s-authored.md" % _stamp())
