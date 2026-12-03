---
name: handoff
description: Rédige le document de passation (contexte, état d'avancement, décisions) avant un changement de modèle, pour que le modèle suivant reprenne sans perte. À utiliser quand une recommandation [shiftwise] le demande, avant que l'utilisateur lance /model, ou quand l'utilisateur demande une passation ou un point d'étape.
allowed-tools: Write, Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" handoff-path)
---

# Rédiger la passation

Un document automatique est de toute façon généré par le hook `PreModelSwitch` à chaque `/model`. Toi, tu ajoutes ce que seul le modèle sortant sait : l'intention, le raisonnement, les doutes.

## Données préparées par le plugin

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/shiftwise.py" handoff-path`

## Procédure

1. Écris le document avec l'outil Write **exactement au chemin indiqué ci-dessus** (suffixe `-authored.md` : c'est ainsi que les hooks le retrouvent et le signalent au modèle entrant).
2. Suis le gabarit. Remplis chaque section à partir de la conversation et des faits extraits ; écris « aucun » plutôt que d'inventer. Sois factuel et dense : 30 à 150 lignes selon la quantité de travail déjà faite.
3. Indique ensuite à l'utilisateur, en deux lignes au plus, le chemin du document et les commandes à lancer (par ex. `/model opus` puis `/effort high`), puis « continue ».

Si les données ci-dessus sont absentes (commande indisponible), écris le document dans `.shiftwise/handoffs/<AAAAMMJJ-HHMMSS>-authored.md` en suivant les mêmes sections : contexte, objectif, avancement, décisions, fichiers clés, hypothèses et doutes, pièges, première action.
