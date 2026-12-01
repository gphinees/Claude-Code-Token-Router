# Résultats du banc d'essai token-router

Runs valides : 72 (exclus : 0 interrompus par la limite d'usage du compte) · dépense totale du banc : 2.21 $ (prix catalogue)

## 1. Par configuration (10 tâches × répétitions)

| Config | Réussite | Coût moyen / tâche | Coût / tâche réussie | Tokens moyens / tâche | Tokens de sortie moyens | Durée moyenne |
|---|---|---|---|---|---|---|
| haiku-medium | 18/18 (100 %) | 0.003 $ | 0.003 $ | 104 972 | 518 | 6 s |
| haiku-medium+plugin | 18/18 (100 %) | 0.012 $ | 0.012 $ | 125 258 | 828 | 8 s |
| sonnet-high | 18/18 (100 %) | 0.049 $ | 0.049 $ | 94 081 | 221 | 6 s |
| sonnet-high+plugin | 18/18 (100 %) | 0.057 $ | 0.057 $ | 85 809 | 222 | 6 s |

## 2. Réussite par tâche (réussites / essais) et coût moyen

| Tâche | Tier visé | haiku-medium | haiku-medium+plugin | sonnet-high | sonnet-high+plugin | tier routé |
|---|---|---|---|---|---|---|
| r01 | T1 | 3/3 · 0.003 $ | 3/3 · 0.004 $ | 3/3 · 0.056 $ | 3/3 · 0.063 $ |  |
| r02 | T1 | 3/3 · 0.003 $ | 3/3 · 0.004 $ | 3/3 · 0.048 $ | 3/3 · 0.057 $ |  |
| r03 | T1 | 3/3 · 0.003 $ | 3/3 · 0.003 $ | 3/3 · 0.046 $ | 3/3 · 0.058 $ |  |
| r04 | T1 | 3/3 · 0.004 $ | 3/3 · 0.055 $ | 3/3 · 0.055 $ | 3/3 · 0.056 $ |  |
| r05 | T1 | 3/3 · 0.004 $ | 3/3 · 0.004 $ | 3/3 · 0.044 $ | 3/3 · 0.054 $ |  |
| r06 | T1 | 3/3 · 0.004 $ | 3/3 · 0.004 $ | 3/3 · 0.046 $ | 3/3 · 0.056 $ |  |

**Oracle** (config fixe la moins chère qui réussit 100 % des essais, tâche par tâche) : r01 → haiku-medium, r02 → haiku-medium, r03 → haiku-medium, r04 → haiku-medium, r05 → haiku-medium+plugin, r06 → haiku-medium ; coût moyen 0.003 $ / tâche.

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
