# Étude comparative : outils « d'économie de tokens » pour Claude Code

Date : décembre 2026. Mesures token-router : `bench/` (12 tâches de code vérifiées par tests cachés, plus 2 dépôts réels pour l'exploration). Chiffres des autres outils : leurs propres annonces et des analyses tierces (sources en bas).

## 0. Résultat final v1.5 (pilote `tr-claude` complet : routage + tests locaux + montée automatique)

17 tâches (12 courtes, 3 longues et ambiguës, 2 difficiles vérifiées contre SQLite et dateutil), tests cachés.

| Configuration | Réussite | Coût moyen / tâche | Tâches difficiles (H1, H2) |
|---|---|---|---|
| Opus 5.5 high seul | 41/42 (98 %) | 0,325 $ | 1,734 $ |
| Sonnet 5.5 high seul | 43/43 (100 %) | 0,111 $ | 0,228 $ |
| Haiku 5.5 seul | 45/45 (100 %) | 0,037 $ | 0,260 $ |
| **tr-claude `economy`** | **21/21 (100 %)** | **0,038 $ (−88 % vs Opus)** | **0,064 $** |
| tr-claude `balanced` | 20/21 (95 %) | 0,076 $ (−77 %) | 0,123 $ |

Lecture honnête :
- **Face à Opus high : −88 % de coût, avec une réussite égale ou supérieure.** Face à Sonnet : −66 %.
- **Face à « Haiku tout le temps » : même coût et même qualité sur ce banc.** La valeur ajoutée du profil `economy` est le **filet de sécurité**. Sur L3 (bug décrit vaguement), les tests locaux ont échoué et le pilote est passé seul de Haiku à Sonnet, qui a réussi. Sans ce filet, « Haiku tout le temps » n'aurait pas eu de deuxième chance.
- Opus n'a jamais fait mieux que les modèles moins chers sur ce banc, et il coûte jusqu'à 1,73 $ par tâche difficile.
- Limite : le banc ne contient toujours aucune tâche où Haiku échoue de façon répétée. La valeur du filet de sécurité est donc démontrée sur un seul cas (L3).

## 0 bis. Compresseurs intégrés (façon RTK et Caveman), mesurés (v1.6)

Pilote complet `economy`, 17 tâches, même campagne, comparaison tâche par tâche :

| Variante | Réussite | Effet médian sur le coût | Effet médian sur les tokens |
|---|---|---|---|
| Sans compresseur | 17/17 | — | — |
| + sorties de commandes compactées (façon RTK) | 17/17 | −2 % | 0 % |
| + réponses télégraphiques (façon Caveman) | 16/17 | +2 % | −1 % |
| + les deux | 17/17 | 0 % | 0 % |

Les totaux semblaient montrer −46 à −72 %, mais l'écart venait d'une seule tâche (H1, 1,02 $ dans la référence à cause d'une montée en gamme). C'est du bruit, pas l'effet des compresseurs.

**Conclusion : sur ce banc, les compresseurs n'apportent rien de mesurable**, car nos tâches produisent peu de sorties et des réponses courtes. Les gains de 60 à 90 % qu'annoncent RTK et Caveman ne peuvent apparaître que sur des projets à longs logs et à longues réponses. Réglages retenus : compression des sorties **activée par défaut** (sans risque et utile sur les projets bavards), style télégraphique **désactivé** (aucun gain mesuré, et le seul échec de la campagne).

## 1. Où part vraiment l'argent (mesuré sur nos 300+ exécutions)

| Composant | Part des **tokens** | Part du **coût** |
|---|---|---|
| Lectures du cache (contexte relu à chaque tour) | ~90 % | 16 à 33 % |
| Écritures du cache (nouveau contexte, début de session) | 5 à 11 % | **37 à 80 %** |
| Tokens de sortie | ~2 % | 5 à 31 % |

Conséquence : un outil qui réduit beaucoup de *tokens* réduit surtout des lectures de cache, facturées 5 à 10 % du prix normal. **Réduire les tokens ≠ réduire la facture.** Le levier qui agit sur tout à la fois est le **prix par token, donc le choix du modèle** (Haiku coûte 1/40 d'Opus).

## 2. Comparatif

| Outil | Levier | Annonce de l'éditeur | Réalité constatée (tiers / nos mesures) |
|---|---|---|---|
| **token-router v1.2** (ce plugin) | choix du modèle + effort par tâche, montée seulement sur échec vérifié | — | **mesuré** : −74 % (profil `balanced`) à **−90 %** (`economy`) du coût face à Opus high, **100 % de réussite** sur tests cachés |
| Caveman | réponses ultra-concises (tokens de sortie) | −65 à −75 % des tokens de sortie | analyses tierces : −4 à −15 % sur une session réelle (la sortie ≈ 2 % des tokens) ; notre version « style concis » : +16 % de coût |
| RTK (Rust Token Killer) | compression des sorties de commandes shell | −60 à −90 % des tokens | pas d'audit indépendant ; n'agit que sur Bash (pas sur Read/Grep) ; la majorité des tokens économisés sont des lectures de cache bon marché |
| CodeGraph | graphe des symboles via serveur MCP | −47 % de tokens, **−16 % de coût** | un test utilisateur : −51 % tokens mais −18 % de coût |
| Graphify | graphe de connaissances du dépôt | « 70× moins de tokens » | chiffre obtenu sur son propre corpus ; à reconstruire quand le code change ; notre carte de projet : +20 à +30 % de coût (django, 2 943 fichiers) |
| Claude Code seul (sans plugin) | `/model`, `/effort`, sous-agents à modèle fixe, cache, auto-compactage | — | référence (Opus high : 0,185 $ / tâche sur notre banc) ; aucun routage automatique par tâche |

## 2 bis. Concurrents directs : plugins qui choisissent le modèle

| Outil | Ce qu'il route | Choix de l'effort | Session principale changée automatiquement | Montée sur échec | Passation avant changement | Économie annoncée | Vérifiée par tests de qualité |
|---|---|---|---|---|---|---|---|
| **token-router v1.2** | session principale (`tr-claude`) + tous les sous-agents | oui | **oui** (`tr-claude`) | oui, sur tests en échec (2 crans) | **oui** (automatique + rédigée) | −74 % (`balanced`) / −90 % (`economy`) | **oui**, banc reproductible dans le dépôt |
| `opusplan` (intégré à Claude Code) | Opus en mode plan, Sonnet en exécution | non | binaire, seulement via le mode plan | non | non | non chiffrée | non |
| claude-model-router | sous-agents | non précisé | non | oui, un seul nouvel essai au cran supérieur | non | −35 à −50 % (auteur) | non publié |
| better-model | sous-agents (bloc lu au démarrage) | **oui** | non | non précisé | non | ~−69 % (38 $ contre 122 $, auteur) | annonce une « légère baisse de qualité » |
| Model Advisor | rien : recommande un modèle et un effort | recommandation | non (conseil à relancer) | non | non | — | — |
| claude-code-router (musistudio) | proxy vers d'autres fournisseurs selon des règles (background / think / longContext) | non | oui, mais par type de requête, pas par difficulté | repli en cas d'erreur | non | — (autre objectif : modèles non-Anthropic) | non |

**Vrais plus de token-router** :
1. C'est le seul à **changer seul le modèle *et* l'effort de la session principale** selon la difficulté. Les autres routent les sous-agents ou se contentent de conseiller.
2. C'est le seul à produire un **document de passation** avant chaque changement de modèle.
3. C'est le seul dont l'économie est **mesurée avec un contrôle de qualité** (tests cachés), sur un banc que n'importe qui peut relancer.
4. Il plafonne les sous-agents au modèle de la session : sans ce plafond, notre banc montrait que 90 % du coût venait d'eux.

**Ce qui n'est pas unique** : le routage des sous-agents, le choix de l'effort (better-model) et la montée en gamme sur échec (claude-model-router).

**Réserve importante** : nos chiffres viennent de notre propre banc, comme ceux des concurrents viennent du leur. Pour affirmer que token-router fait mieux, il faut un **match direct** : installer better-model et claude-model-router et les faire passer sur le même banc.

## 2 ter. Match direct mesuré (même banc, 12 tâches × 2, tests cachés)

Session principale sur Opus 5.5 / high, comme le supposent better-model et claude-model-router :

| Configuration | Réussite | Coût / tâche | vs Opus seul |
|---|---|---|---|
| Opus high, sans plugin | 100 % | 0,185 $ | — |
| claude-model-router (bloc de routage) | 100 % | 0,190 $ | +3 % |
| better-model (`init` : agents + bloc CLAUDE.md) | 100 % | 0,212 $ | +15 % |
| token-router dans `claude` classique | 100 % | 0,226 $ | +22 % |
| token-router + délégation vers le bas (expérimental) | 100 % | 0,241 $ | +30 % (Opus = 74 % du coût malgré 23/24 délégations) |
| **token-router via `tr-claude`, profil `balanced`** | 100 % | **0,049 $** | **−74 %** |
| **token-router via `tr-claude`, profil `economy`** | 100 % | **0,019 $** | **−90 %** |

À retenir :
- **Quand la session principale reste sur Opus, aucun des trois plugins n'économise quoi que ce soit** sur ces tâches. Les écarts de +3 à +22 % viennent du contexte ajouté et du bruit de mesure. Ces plugins n'agissent que sur les sous-agents, or la session principale représente ici ~100 % de la facture.
- **Seul le changement du modèle principal économise vraiment**, et token-router est le seul à le faire automatiquement (`tr-claude`).
- Déléguer depuis Opus vers des sous-agents moins chers ne paie pas sur des tâches courtes : le coût fixe d'Opus (ouverture de session, brief, relecture) annule le gain. Cette option est donc désactivée par défaut.
- Si vous utilisez `claude` classique, lancez la session sur Sonnet (`claude --model sonnet`) et laissez le plugin monter en gamme quand c'est nécessaire. Mesuré : 0,137 à 0,146 $ / tâche, soit −21 à −26 %.

## 2 quater. Tâches longues et ambiguës, et `claude` classique sur Sonnet

Tâches L1 à L3 : codes promo, réservations de stock thread-safe, chasse aux bugs décrite vaguement. Multi-fichiers, 2 essais chacune.

| Configuration | Réussite | Coût / tâche |
|---|---|---|
| Haiku 5.5 seul | 6/6 | **0,014 $** |
| Sonnet 5.5 high seul | 6/6 | 0,140 $ |
| tr-claude `economy` (un seul message, sans montée) | 5/6 | 0,156 $ |
| tr-claude `balanced` (un seul message, sans montée) | 5/6 | 0,203 $ |
| Opus 5.5 high seul | 5/6 | 0,388 $ |

`claude` classique lancé sur Sonnet, avec le plugin v1.4 : 0,119 $ (tâches courtes) et 0,262 $ (longues), contre 0,091 $ et 0,140 $ pour Sonnet sans plugin, **à qualité égale**.

À retenir :
- **Même sur des tâches longues et floues, le modèle le plus cher n'a pas fait mieux** : Opus a raté une fois la chasse aux bugs, Haiku jamais. Les modèles 5.5 « bas de gamme » suffisent pour ce type de travail.
- **Dans `claude` classique, déléguer vers un modèle supérieur coûte plus cher sans gain de qualité mesurable** sur ce banc. La valeur de token-router passe par `tr-claude`, qui change le modèle lui-même sans dupliquer le travail.
- Limite : un banc où même Haiku réussit tout ne peut pas montrer de gain de qualité. Il faudrait des tâches où les modèles bas de gamme échouent vraiment pour mesurer la valeur de la montée en gamme.

## 3. Où se situe token-router

- **Sur le coût, c'est le levier le plus fort mesuré** : −74 à −90 %, contre −4 à −18 % de coût réel pour les outils qui compressent le contexte ou la sortie. C'est aussi le seul des outils comparés à avoir été vérifié ici par des **tests cachés de qualité**.
- **Sur le nombre de tokens, il ne gagne pas** : Haiku lit plus de tokens qu'Opus. Si votre limite est comptée en tokens et non en coût, les compresseurs (RTK, Caveman) restent utiles.
- **Les leviers sont complémentaires** : le routage réduit le prix de chaque token, les compresseurs réduisent le volume. Leurs effets se multiplient, par exemple −90 % puis −10 % sur le reste. Cette combinaison n'est pas encore mesurée.

Limites de notre banc : tâches courtes et bien définies (Haiku y réussit tout) ; 2 à 3 répétitions par cas ; Fable 5.2 non disponible sur le compte de test. Sur des tâches longues et ambiguës, l'écart avec Opus sera plus faible : la montée sur échec est justement là pour ça.

## 4. Ce qui le rendrait encore plus performant (par ordre d'impact attendu)

1. **Choisir le profil `economy`** quand vos projets ont des tests : −90 % mesuré, le filet de sécurité (montée sur tests en échec) restant actif.
2. **Limiter les écritures de cache**, le poste le plus cher (37 à 80 % du coût). Réutiliser une même session plutôt qu'en ouvrir une nouvelle par tâche. Éviter d'alterner les modèles, car chaque bascule réécrit tout le contexte. Garder un `CLAUDE.md` court (`/token-router:audit`).
3. **Combiner avec un compresseur de sorties** (RTK ou l'option `compact_output`) sur les projets qui produisent beaucoup de logs. À mesurer sur un projet réel avant de l'activer par défaut.
4. **Élargir le banc** : tâches longues, plusieurs fichiers, spécifications floues, et vos propres projets. C'est là que se jouera le réglage fin entre `economy` et `balanced`.

## Sources

- Concurrents directs : [claude-model-router](https://jdogresorg.github.io/claude-model-router/), [better-model](https://cdn.jsdelivr.net/npm/better-model@0.10.0/README.md), [Model Advisor](https://jaace.github.io/claude-model-advisor/), [claude-code-router](https://github.com/musistudio/claude-code-router), [opusplan (doc officielle)](https://code.claude.com/docs/en/model-config), [demande « auto » sur Claude Code](https://github.com/anthropics/claude-code/issues/16620)

- Caveman : [README / analyse](https://pantheon-org.github.io/agentic-context/analysis/juliusbrussee-caveman/), [The New Stack](https://thenewstack.io/caveman-mode-token-savings/), [revue DEV](https://dev.to/andrew-ooo/caveman-review-the-claude-code-skill-that-cuts-65-of-tokens-2boe)
- RTK : [dépôt rtk-ai/rtk](https://github.com/rtk-ai/rtk), [guide DEV](https://dev.to/max_quimby/cut-claude-code-token-costs-60-90-with-rtk-hands-on-guide-42op)
- CodeGraph / Graphify : [CodeGraph (Medium)](https://medium.com/kd-agentic/codegraph-the-open-source-knowledge-graph-that-makes-ai-coding-tools-dramatically-cheaper-190f8b89f8a7), [guide CodeGraph (DEV)](https://dev.to/jovan_chan_9500711396d4e6/codegraph-setup-guide-2026-cut-claude-code-tool-calls-by-58-41ln), [Graphify (MindStudio)](https://www.mindstudio.ai/blog/graphify-claude-code-knowledge-graph-large-codebase-70x)
- Nos mesures : `bench/results/REPORT.md`, `REPORT_real.md`, `REPORT_django.md`
