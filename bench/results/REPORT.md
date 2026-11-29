# Résultats du banc d'essai token-router

Runs : 179 · dépense totale du banc : 19.61 $

## 1. Par configuration (10 tâches × répétitions)

| Config | Réussite | Coût moyen / tâche | Coût / tâche réussie | Tokens moyens / tâche | Tokens de sortie moyens | Durée moyenne |
|---|---|---|---|---|---|---|
| haiku-medium | 27/30 (90 %) | 0.007 $ | 0.007 $ | 252 825 | 3 342 | 19 s |
| sonnet-high | 27/30 (90 %) | 0.080 $ | 0.089 $ | 164 478 | 1 938 | 16 s |
| opus-medium | 27/30 (90 %) | 0.149 $ | 0.166 $ | 152 315 | 1 624 | 21 s |
| opus-high | 27/30 (90 %) | 0.167 $ | 0.186 $ | 180 637 | 2 041 | 26 s |
| routed | 27/30 (90 %) | 0.136 $ | 0.151 $ | 171 763 | 1 978 | 21 s |
| delegate-sonnet | 25/29 (86 %) | 0.118 $ | 0.137 $ | 188 622 | 2 483 | 22 s |

## 2. Réussite par tâche (réussites / essais) et coût moyen

| Tâche | Tier visé | haiku-medium | sonnet-high | opus-medium | opus-high | routed | delegate-sonnet | tier routé |
|---|---|---|---|---|---|---|---|---|
| t01 | T0 | 3/3 · 0.003 $ | 3/3 · 0.055 $ | 3/3 · 0.116 $ | 3/3 · 0.112 $ | 3/3 · 0.005 $ | 3/3 · 0.085 $ | 0 |
| t02 | T1 | 3/3 · 0.003 $ | 3/3 · 0.046 $ | 3/3 · 0.092 $ | 3/3 · 0.091 $ | 3/3 · 0.108 $ | 3/3 · 0.055 $ | 3 |
| t03 | T2 | 3/3 · 0.005 $ | 3/3 · 0.061 $ | 3/3 · 0.124 $ | 3/3 · 0.148 $ | 3/3 · 0.069 $ | 3/3 · 0.070 $ | 2 |
| t04 | T2 | 3/3 · 0.003 $ | 3/3 · 0.060 $ | 3/3 · 0.136 $ | 3/3 · 0.133 $ | 3/3 · 0.073 $ | 3/3 · 0.067 $ | 2 |
| t05 | T3 | 3/3 · 0.005 $ | 3/3 · 0.079 $ | 3/3 · 0.136 $ | 3/3 · 0.160 $ | 3/3 · 0.152 $ | 3/3 · 0.081 $ | 3 |
| t06 | T3 | 3/3 · 0.008 $ | 3/3 · 0.135 $ | 3/3 · 0.204 $ | 3/3 · 0.236 $ | 3/3 · 0.115 $ | 3/3 · 0.102 $ | 2 |
| t07 | T4 | 3/3 · 0.008 $ | 3/3 · 0.069 $ | 3/3 · 0.124 $ | 3/3 · 0.137 $ | 3/3 · 0.147 $ | 3/3 · 0.076 $ | 4 |
| t08 | T4 | 3/3 · 0.004 $ | 3/3 · 0.059 $ | 3/3 · 0.126 $ | 3/3 · 0.128 $ | 3/3 · 0.186 $ | 2/3 · 0.156 $ | 4 |
| t09 | T4 | 0/3 · 0.015 $ | 0/3 · 0.122 $ | 0/3 · 0.243 $ | 0/3 · 0.282 $ | 0/3 · 0.291 $ | 0/3 · 0.316 $ | 4 |
| t10 | T4 | 3/3 · 0.012 $ | 3/3 · 0.116 $ | 3/3 · 0.190 $ | 3/3 · 0.243 $ | 3/3 · 0.217 $ | 2/2 · 0.205 $ | 3 |

**Oracle** (config fixe la moins chère qui réussit 100 % des essais, tâche par tâche) : t01 → haiku-medium, t02 → haiku-medium, t03 → haiku-medium, t04 → haiku-medium, t05 → haiku-medium, t06 → haiku-medium, t07 → haiku-medium, t08 → haiku-medium, t10 → haiku-medium ; coût moyen 0.006 $ / tâche.

## 3. Économies du routage automatique

| Comparé à | Coût | Tokens | Réussite (routé vs réf.) |
|---|---|---|---|
| routed vs opus-high | -18 % | -5 % | 90 % vs 90 % |
| delegate-sonnet vs opus-high | -29 % | +4 % | 86 % vs 90 % |
| routed vs opus-medium | -9 % | +13 % | 90 % vs 90 % |
| delegate-sonnet vs opus-medium | -21 % | +24 % | 86 % vs 90 % |
| routed vs sonnet-high | +70 % | +4 % | 90 % vs 90 % |
| delegate-sonnet vs sonnet-high | +48 % | +15 % | 86 % vs 90 % |
| routed vs haiku-medium | +1948 % | -32 % | 90 % vs 90 % |
| delegate-sonnet vs haiku-medium | +1681 % | -25 % | 86 % vs 90 % |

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
