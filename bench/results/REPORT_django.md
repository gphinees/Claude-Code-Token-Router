# Résultats du banc d'essai token-router

Runs valides : 72 (exclus : 0 interrompus par la limite d'usage du compte) · dépense totale du banc : 2.43 $ (prix catalogue)

## 1. Par configuration (10 tâches × répétitions)

| Config | Réussite | Coût moyen / tâche | Coût / tâche réussie | Tokens moyens / tâche | Tokens de sortie moyens | Durée moyenne |
|---|---|---|---|---|---|---|
| haiku-medium | 17/18 (94 %) | 0.005 $ | 0.005 $ | 167 419 | 925 | 10 s |
| haiku-medium+plugin | 17/18 (94 %) | 0.006 $ | 0.006 $ | 180 726 | 1 442 | 18 s |
| sonnet-high | 18/18 (100 %) | 0.054 $ | 0.054 $ | 95 574 | 264 | 8 s |
| sonnet-high+plugin | 18/18 (100 %) | 0.070 $ | 0.070 $ | 128 218 | 525 | 14 s |

## 2. Réussite par tâche (réussites / essais) et coût moyen

| Tâche | Tier visé | haiku-medium | haiku-medium+plugin | sonnet-high | sonnet-high+plugin | tier routé |
|---|---|---|---|---|---|---|
| d01 | T1 | 3/3 · 0.004 $ | 3/3 · 0.005 $ | 3/3 · 0.050 $ | 3/3 · 0.071 $ |  |
| d02 | T1 | 3/3 · 0.004 $ | 3/3 · 0.007 $ | 3/3 · 0.051 $ | 3/3 · 0.073 $ |  |
| d03 | T1 | 3/3 · 0.003 $ | 2/3 · 0.005 $ | 3/3 · 0.055 $ | 3/3 · 0.070 $ |  |
| d04 | T1 | 2/3 · 0.004 $ | 3/3 · 0.005 $ | 3/3 · 0.053 $ | 3/3 · 0.061 $ |  |
| d05 | T1 | 3/3 · 0.004 $ | 3/3 · 0.006 $ | 3/3 · 0.055 $ | 3/3 · 0.073 $ |  |
| d06 | T1 | 3/3 · 0.010 $ | 3/3 · 0.008 $ | 3/3 · 0.062 $ | 3/3 · 0.072 $ |  |

**Oracle** (config fixe la moins chère qui réussit 100 % des essais, tâche par tâche) : d01 → haiku-medium, d02 → haiku-medium, d03 → haiku-medium, d04 → haiku-medium+plugin, d05 → haiku-medium, d06 → haiku-medium+plugin ; coût moyen 0.005 $ / tâche.

## 3. Économies du routage automatique

| Comparé à | Coût | Tokens | Réussite (routé vs réf.) |
|---|---|---|---|

## 4. Coût fixe d'une nouvelle session (« Réponds OK »)

| Config | Coût | Remarque |
|---|---|---|
| haiku-medium | 0.0021 $ | OK |
| sonnet-high | 0.0399 $ | OK |
| opus-medium | 0.0903 $ | OK |
| opus-high | 0.0903 $ | OK |
| fable-high | 0.0000 $ | Fable 5.2 requires usage credits. Switch to another model to continue. |

## 5. Conversation de 5 demandes (recherche → champ → bug → concurrence → « merci »)

| Mode | Rep | Coût total | Réussite (t04,t05,t07) | Bascules | Passations |
|---|---|---|---|---|---|
| autopilot | 0 | 0.533 $ | 3/3 | opus/high | 0 |
| opus-high | 0 | 0.530 $ | 3/3 | – | 0 |
| sonnet-high | 0 | 0.250 $ | 3/3 | – | 0 |
| autopilot | 1 | 0.281 $ | 3/3 | opus/high | 0 |
| opus-high | 1 | 0.301 $ | 3/3 | – | 0 |
| sonnet-high | 1 | 0.133 $ | 3/3 | – | 0 |

Moyennes : autopilot 0.407 $ ; opus-high 0.416 $ ; sonnet-high 0.191 $

## 6. Classifieur (60 demandes étiquetées)

```json
{
 "regex": {
  "n": 56,
  "exact": 0.768,
  "within_1": 0.857,
  "model_agreement": 0.857,
  "under_routing": 0.107,
  "over_routing": 0.054,
  "severe_under (>=2 tiers)": 2,
  "severe_over (>=2 tiers)": 2,
  "neutral_correct": "4/4"
 },
 "classify_latency_ms": {
  "median": 0.058,
  "max": 5.294
 },
 "hook_process_latency_ms": {
  "median": 40.6,
  "max": 63.3
 },
 "haiku": {
  "n": 56,
  "exact": 0.482,
  "within_1": 0.857,
  "model_agreement": 0.732,
  "under_routing": 0.429,
  "over_routing": 0.089,
  "severe_under (>=2 tiers)": 8,
  "severe_over (>=2 tiers)": 0,
  "neutral_correct": "2/4",
  "cost_usd_total": 0.0217
 }
}
```
