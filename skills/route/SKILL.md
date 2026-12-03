---
name: route
description: Explique quel modèle et quel effort shiftwise choisit pour une tâche donnée, et affiche l'état de la session (modèle, effort, dernières décisions, dernière passation). À utiliser quand l'utilisateur demande « quel modèle pour… », « pourquoi ce modèle », ou l'état du routage.
argument-hint: "[description de la tâche]"
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" status), Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" route *)
---

# Expliquer le routage

## État de la session

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" status`

## Décision pour la tâche demandée

Tâche : $ARGUMENTS

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" route "$ARGUMENTS"`

## Restitution

Résume en quelques lignes : tier, modèle, effort, raisons, et les commandes à lancer si un changement est recommandé (si aucune tâche n'est fournie, ne commente que l'état). Si ta propre compréhension du projet contredit la classification (par exemple une tâche d'apparence triviale qui touche du code critique), dis-le et propose l'override adapté (`tr:t4`, `tr:opus`…) ou une règle à ajouter au profil `.claude/shiftwise.json`.
