---
name: setup-profile
description: Analyse le projet (stack, tests, CI, zones critiques) et crée ou met à jour le profil .claude/shiftwise.json qui guide le choix du modèle et de l'effort. À utiliser à la première installation, quand le routage semble inadapté au projet, ou quand l'utilisateur veut décrire son projet et ses contraintes.
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" detect), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" profile-template), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" route *)
---

# Créer le profil projet

Le profil décrit le projet ; chaque décision de routage s'appuie dessus.

## Détection automatique

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" detect`

## Gabarit du profil

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" profile-template`

## Procédure

1. Complète la détection par une exploration ciblée : README, manifestes, tests, CI, répertoires sensibles (auth, billing, migrations, infra). Si le dépôt est grand, délègue cette lecture à `shiftwise:scout`.
2. Pose à l'utilisateur, en une seule question groupée, uniquement ce que le code ne dit pas : but du projet, contraintes (qualité, délais, budget), zones critiques, accès à Claude Fable 5.2 (sinon `policy.limits.max_model: "opus"`), préférence « pause » ou « advise » quand un modèle plus capable est recommandé.
3. Écris `.claude/shiftwise.json` (JSON valide, sans les valeurs d'exemple « ex. »). Ajoute `.shiftwise/state/` au `.gitignore` du projet s'il n'y est pas (les passations dans `.shiftwise/handoffs/` peuvent être versionnées ou ignorées, au choix de l'utilisateur).
4. Vérifie avec deux ou trois tâches typiques du projet : `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" route "<tâche>"`, et montre les résultats à l'utilisateur.
