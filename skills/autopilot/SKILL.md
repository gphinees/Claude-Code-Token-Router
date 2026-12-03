---
name: autopilot
description: Installe et explique sw, le pilote automatique qui change lui-même le modèle et l'effort de la session principale à chaque demande (sans /model ni /effort). À utiliser quand l'utilisateur veut que le choix du modèle soit entièrement automatique ou demande comment activer le pilote automatique.
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" install-launcher)
---

# Pilote automatique (sw)

## Installation du lanceur

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" install-launcher`

## À expliquer à l'utilisateur (brièvement)

- Dans `claude` classique, le plugin travaille déjà en autonomie : quand un modèle plus capable est nécessaire, la tâche est exécutée par un sous-agent routé automatiquement (mode `delegate`). Seul le modèle de la conversation principale ne peut pas y changer, car Claude Code ne le permet pas à un plugin.
- `sw`, lancé dans un terminal à la racine du projet, pilote Claude Code et **change lui-même le modèle et l'effort de la session principale** avant chaque demande. Il monte en capacité tout de suite et ne redescend qu'après plusieurs demandes légères, pour préserver le cache. Le document de passation est généré automatiquement avant chaque changement de modèle, et la passation rédigée est demandée au modèle sortant dès qu'il y a du travail à transmettre.
- Options : `--yes-edits` (Edit et Write sans confirmation), `--allow-all` (tous les outils sans confirmation, à réserver à un environnement isolé), `--model`/`--effort` (épingler). Toute autre option est transmise à `claude` après `--` (ex. `sw -- --resume <id>`). Dans la session : `/status`, `/pin <modèle> [effort]`, `/auto`, `/quit`.
- Limite : `sw` est une interface texte simple (pas l'interface plein écran de Claude Code). Les permissions des outils sont demandées dans le terminal.
