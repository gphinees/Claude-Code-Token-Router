---
name: audit
description: Audit gratuit de ce qui coûte des tokens à chaque session (CLAUDE.md trop long ou obsolète, serveurs MCP inutiles) et régénération de la carte du projet. À utiliser quand l'utilisateur veut réduire sa consommation de tokens ou installe le plugin.
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" audit), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" map)
---

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" audit`

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" map`

Résume les constats en quelques lignes et propose les corrections concrètes (sans les appliquer sans accord) : consignes obsolètes à supprimer du CLAUDE.md, contenu à déplacer dans des skills, serveurs MCP à désactiver.
