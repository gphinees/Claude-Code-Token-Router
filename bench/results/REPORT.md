# Résultats du banc d'essai token-router

Runs valides : 197 (exclus : 35 interrompus par la limite d'usage du compte) · dépense totale du banc : 24.33 $ (prix catalogue)

## 1. Par configuration (10 tâches × répétitions)

| Config | Réussite | Coût moyen / tâche | Coût / tâche réussie | Tokens moyens / tâche | Tokens de sortie moyens | Durée moyenne |
|---|---|---|---|---|---|---|
| haiku-medium | 31/33 (94 %) | 0.008 $ | 0.008 $ | 267 720 | 4 541 | 24 s |
| sonnet-high | 31/33 (94 %) | 0.098 $ | 0.104 $ | 178 816 | 3 082 | 23 s |
| opus-medium | 30/32 (94 %) | 0.157 $ | 0.168 $ | 160 261 | 1 874 | 23 s |
| opus-high | 30/31 (97 %) | 0.173 $ | 0.179 $ | 177 579 | 2 302 | 27 s |
| routed | 29/30 (97 %) | 0.142 $ | 0.147 $ | 177 067 | 2 158 | 23 s |
| routed-escalate | 11/12 (92 %) | 0.084 $ | 0.091 $ | 393 216 | 7 555 | 42 s |
| delegate-sonnet | 26/26 (100 %) | 0.146 $ | 0.146 $ | 222 232 | 3 178 | 28 s |

## 2. Réussite par tâche (réussites / essais) et coût moyen

| Tâche | Tier visé | haiku-medium | sonnet-high | opus-medium | opus-high | routed | routed-escalate | delegate-sonnet | tier routé |
|---|---|---|---|---|---|---|---|---|---|
| t01 | T0 | 3/3 · 0.003 $ | 3/3 · 0.055 $ | 3/3 · 0.116 $ | 3/3 · 0.112 $ | 3/3 · 0.005 $ | 1/1 · 0.009 $ | 3/3 · 0.085 $ | 0 |
| t02 | T1 | 3/3 · 0.003 $ | 3/3 · 0.046 $ | 3/3 · 0.092 $ | 3/3 · 0.091 $ | 3/3 · 0.108 $ | 1/1 · 0.009 $ | 3/3 · 0.055 $ | 3 |
| t03 | T2 | 3/3 · 0.005 $ | 3/3 · 0.061 $ | 3/3 · 0.124 $ | 3/3 · 0.148 $ | 3/3 · 0.069 $ | 1/1 · 0.116 $ | 3/3 · 0.070 $ | 2 |
| t04 | T2 | 3/3 · 0.003 $ | 3/3 · 0.060 $ | 3/3 · 0.136 $ | 3/3 · 0.133 $ | 3/3 · 0.073 $ | 1/1 · 0.011 $ | 3/3 · 0.067 $ | 2 |
| t05 | T3 | 3/3 · 0.005 $ | 3/3 · 0.079 $ | 3/3 · 0.136 $ | 3/3 · 0.160 $ | 3/3 · 0.152 $ | 1/1 · 0.013 $ | 3/3 · 0.081 $ | 3 |
| t06 | T3 | 3/3 · 0.008 $ | 3/3 · 0.135 $ | 3/3 · 0.204 $ | 3/3 · 0.236 $ | 3/3 · 0.115 $ | 1/1 · 0.015 $ | 2/2 · 0.113 $ | 2 |
| t07 | T4 | 3/3 · 0.008 $ | 3/3 · 0.069 $ | 3/3 · 0.124 $ | 3/3 · 0.137 $ | 3/3 · 0.147 $ | 1/1 · 0.087 $ | 2/2 · 0.079 $ | 4 |
| t08 | T4 | 3/3 · 0.004 $ | 3/3 · 0.059 $ | 3/3 · 0.126 $ | 3/3 · 0.128 $ | 3/3 · 0.186 $ | 1/1 · 0.069 $ | 2/2 · 0.198 $ | 4 |
| t09 | T4 | 2/2 · 0.010 $ | 2/2 · 0.119 $ | 2/2 · 0.241 $ | 2/2 · 0.259 $ | 1/1 · 0.301 $ | 1/1 · 0.110 $ | 1/1 · 0.649 $ | 4 |
| t10 | T4 | 3/3 · 0.012 $ | 3/3 · 0.116 $ | 3/3 · 0.190 $ | 3/3 · 0.243 $ | 3/3 · 0.217 $ | 1/1 · 0.009 $ | 2/2 · 0.205 $ | 3 |
| t11 | T4 | 2/2 · 0.028 $ | 2/2 · 0.313 $ | 1/1 · 0.371 $ | 1/1 · 0.443 $ | 1/1 · 0.388 $ | 1/1 · 0.408 $ | 1/1 · 0.534 $ | 3 |
| t12 | T4 | 0/2 · 0.011 $ | 0/2 · 0.163 $ | 0/2 · 0.220 $ | 0/1 · 0.238 $ | 0/1 · 0.357 $ | 0/1 · 0.148 $ | 1/1 · 0.358 $ | 4 |

**Oracle** (config fixe la moins chère qui réussit 100 % des essais, tâche par tâche) : t01 → haiku-medium, t02 → haiku-medium, t03 → haiku-medium, t04 → haiku-medium, t05 → haiku-medium, t06 → haiku-medium, t07 → haiku-medium, t08 → haiku-medium, t09 → haiku-medium, t10 → routed-escalate, t11 → haiku-medium ; coût moyen 0.008 $ / tâche.

## 3. Économies du routage automatique

| Comparé à | Coût | Tokens | Réussite (routé vs réf.) |
|---|---|---|---|
| routed vs opus-high | -18 % | -0 % | 97 % vs 97 % |
| delegate-sonnet vs opus-high | -15 % | +25 % | 100 % vs 97 % |
| routed vs opus-medium | -10 % | +10 % | 97 % vs 94 % |
| delegate-sonnet vs opus-medium | -7 % | +39 % | 100 % vs 94 % |
| routed vs sonnet-high | +45 % | -1 % | 97 % vs 94 % |
| delegate-sonnet vs sonnet-high | +49 % | +24 % | 100 % vs 94 % |
| routed vs haiku-medium | +1754 % | -34 % | 97 % vs 94 % |
| delegate-sonnet vs haiku-medium | +1809 % | -17 % | 100 % vs 94 % |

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
