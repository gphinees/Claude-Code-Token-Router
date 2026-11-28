---
name: routing
description: Politique de choix du modèle et de l'effort (token-router). À appliquer dès qu'un message contient « [token-router] », avant de déléguer à un sous-agent, avant de lancer un travail long, coûteux ou risqué, ou quand l'utilisateur demande quel modèle ou quel effort utiliser.
---

# Routage modèle + effort (qualité d'abord, puis tokens)

Les hooks du plugin classent chaque demande et chaque délégation, puis :
- **sous-agents** : ils fixent automatiquement `model` et `effort` sur chaque appel Agent. Tu n'as rien à faire ; n'indique `model`/`effort` toi-même que pour une raison précise liée au projet (le hook la respecte, sauf si un signal de risque impose un modèle plus capable) ;
- **session principale** : si un message `[token-router]` contient « Mode autonome », exécute la tâche via le sous-agent indiqué, avec un brief autonome terminé par la balise `tr:tN` fournie, sans rien demander à l'utilisateur ; puis vérifie et restitue le résultat. Dans les modes « pause » / « advise », suis la recommandation telle qu'elle est formulée. Sous `tr-claude`, le modèle et l'effort sont changés automatiquement : ne propose jamais `/model` ni `/effort`.

## Échelle utilisée (sources : docs « Choisir un modèle » et « Optimiser coût et intelligence »)

| Tier | Usage | Modèle / effort |
|---|---|---|
| T0 trivial | modification mécanique, locale, facile à vérifier | Haiku 5.5 / low |
| T1 explore | recherche, lecture, résumé, inventaire | Haiku 5.5 / medium |
| T2 routine | code ou texte bien spécifié, vérifiable par tests | Sonnet 5.5 / high |
| T3 standard | travail agentique de code courant (défaut si incertain) | Opus 5.5 / medium |
| T4 complex | architecture, débogage difficile, code risqué, revue | Opus 5.5 / high |
| T5 critical | très difficile ou critique | Opus 5.5 / xhigh |
| T6 frontier | très long, recherche approfondie, échec d'Opus xhigh | Fable 5.2 / high |

Règles : en cas de doute on monte d'un cran (qualité d'abord) ; un signal de risque (sécurité, paiement, prod, données) impose au moins T4 ; un échec signalé par l'utilisateur fait monter d'un cran ; on augmente l'effort avant de changer de modèle.

## Délégation (orchestrateur)

Délègue quand la tâche se découpe en morceaux indépendants ou qu'elle remplirait ton contexte de lectures :
- recherche ou lecture en plusieurs fichiers → `token-router:scout` ;
- tests, lint, build → `token-router:verifier`. Quand le résultat est vérifiable, préfère « effort bas, puis relance des seuls échecs avec plus d'effort » (environ 40 % moins cher que tout en `high` pour le même taux de réussite, selon la doc) ;
- modification bien spécifiée → `token-router:implementer` ;
- conception ou plan → `token-router:architect` ; revue avant livraison → `token-router:reviewer` ;
- problème que les autres n'ont pas résolu → `token-router:deep-solver`.

Ne délègue pas une chaîne de travail dépendante qui tient dans ton contexte : la doc montre qu'un seul modèle à effort plus bas y gagne.

## Hygiène de coût (sans perte de qualité)

- Changer de modèle ou d'effort réécrit le cache de prompt : regroupe les changements aux transitions naturelles (début d'une nouvelle tâche) plutôt que d'alterner.
- Garde les réponses concises ; ne relis pas des fichiers déjà en contexte.
- Overrides utilisateur reconnus dans un prompt : `tr:off`, `tr:haiku|sonnet|opus|fable`, `tr:effort=<niveau>`, `tr:t0`…`tr:t6`.
- Pour expliquer une décision : `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tr.py" route "<texte de la tâche>"`.
