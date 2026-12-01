# Résultats du banc d'essai token-router

Runs valides : 421 (exclus : 26 interrompus par la limite d'usage du compte) · dépense totale du banc : 58.76 $ (prix catalogue)

## 1. Par configuration (10 tâches × répétitions)

| Config | Réussite | Coût moyen / tâche | Coût / tâche réussie | Tokens moyens / tâche | Tokens de sortie moyens | Durée moyenne |
|---|---|---|---|---|---|---|
| haiku-medium | 34/34 (100 %) | 0.008 $ | 0.008 $ | 279 814 | 4 625 | 28 s |
| sonnet-high | 34/34 (100 %) | 0.096 $ | 0.096 $ | 174 038 | 2 998 | 23 s |
| opus-medium | 33/33 (100 %) | 0.161 $ | 0.161 $ | 164 415 | 1 972 | 24 s |
| opus-high | 33/33 (100 %) | 0.185 $ | 0.185 $ | 192 322 | 2 615 | 30 s |
| routed | 32/32 (100 %) | 0.147 $ | 0.147 $ | 179 496 | 2 222 | 23 s |
| routed-escalate | 35/35 (100 %) | 0.085 $ | 0.085 $ | 341 910 | 6 443 | 38 s |
| routed-aggressive | 24/24 (100 %) | 0.108 $ | 0.108 $ | 465 377 | 9 687 | 53 s |
| escalate-v12 | 24/24 (100 %) | 0.049 $ | 0.049 $ | 377 056 | 9 135 | 56 s |
| aggressive-v12 | 24/24 (100 %) | 0.019 $ | 0.019 $ | 555 923 | 14 880 | 68 s |
| better-model | 24/24 (100 %) | 0.212 $ | 0.212 $ | 206 689 | 3 045 | 35 s |
| claude-model-router | 24/24 (100 %) | 0.190 $ | 0.190 $ | 172 740 | 2 650 | 26 s |
| opus-high+plugin | 24/24 (100 %) | 0.226 $ | 0.226 $ | 196 232 | 3 391 | 33 s |
| opus-high+plugin-v13 | 24/24 (100 %) | 0.251 $ | 0.251 $ | 232 628 | 4 107 | 40 s |
| opus-high+plugin-v13b | 24/24 (100 %) | 0.241 $ | 0.241 $ | 340 846 | 7 994 | 56 s |
| delegate-sonnet | 28/28 (100 %) | 0.137 $ | 0.137 $ | 218 303 | 3 088 | 27 s |

## 2. Réussite par tâche (réussites / essais) et coût moyen

| Tâche | Tier visé | haiku-medium | sonnet-high | opus-medium | opus-high | routed | routed-escalate | routed-aggressive | escalate-v12 | aggressive-v12 | better-model | claude-model-router | opus-high+plugin | opus-high+plugin-v13 | opus-high+plugin-v13b | delegate-sonnet | tier routé |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| t01 | T0 | 3/3 · 0.003 $ | 3/3 · 0.055 $ | 3/3 · 0.116 $ | 3/3 · 0.112 $ | 3/3 · 0.005 $ | 3/3 · 0.006 $ | 2/2 · 0.004 $ | 2/2 · 0.004 $ | 2/2 · 0.004 $ | 2/2 · 0.133 $ | 2/2 · 0.125 $ | 2/2 · 0.135 $ | 2/2 · 0.138 $ | 2/2 · 0.131 $ | 3/3 · 0.085 $ | 0 |
| t02 | T1 | 3/3 · 0.003 $ | 3/3 · 0.046 $ | 3/3 · 0.092 $ | 3/3 · 0.091 $ | 3/3 · 0.108 $ | 3/3 · 0.005 $ | 2/2 · 0.003 $ | 2/2 · 0.005 $ | 2/2 · 0.004 $ | 2/2 · 0.107 $ | 2/2 · 0.101 $ | 2/2 · 0.112 $ | 2/2 · 0.110 $ | 2/2 · 0.122 $ | 3/3 · 0.055 $ | 3 |
| t03 | T2 | 3/3 · 0.005 $ | 3/3 · 0.061 $ | 3/3 · 0.124 $ | 3/3 · 0.148 $ | 3/3 · 0.069 $ | 3/3 · 0.046 $ | 2/2 · 0.011 $ | 2/2 · 0.012 $ | 2/2 · 0.011 $ | 2/2 · 0.142 $ | 2/2 · 0.144 $ | 2/2 · 0.152 $ | 2/2 · 0.151 $ | 2/2 · 0.208 $ | 3/3 · 0.070 $ | 2 |
| t04 | T2 | 3/3 · 0.003 $ | 3/3 · 0.060 $ | 3/3 · 0.136 $ | 3/3 · 0.133 $ | 3/3 · 0.073 $ | 3/3 · 0.009 $ | 2/2 · 0.010 $ | 2/2 · 0.010 $ | 2/2 · 0.009 $ | 2/2 · 0.148 $ | 2/2 · 0.146 $ | 2/2 · 0.140 $ | 2/2 · 0.142 $ | 2/2 · 0.192 $ | 3/3 · 0.067 $ | 2 |
| t05 | T3 | 3/3 · 0.005 $ | 3/3 · 0.079 $ | 3/3 · 0.136 $ | 3/3 · 0.160 $ | 3/3 · 0.152 $ | 3/3 · 0.145 $ | 2/2 · 0.172 $ | 2/2 · 0.011 $ | 2/2 · 0.020 $ | 2/2 · 0.155 $ | 2/2 · 0.152 $ | 2/2 · 0.186 $ | 2/2 · 0.194 $ | 2/2 · 0.177 $ | 3/3 · 0.081 $ | 3 |
| t06 | T3 | 3/3 · 0.008 $ | 3/3 · 0.135 $ | 3/3 · 0.204 $ | 3/3 · 0.236 $ | 3/3 · 0.115 $ | 3/3 · 0.101 $ | 2/2 · 0.092 $ | 2/2 · 0.021 $ | 2/2 · 0.045 $ | 2/2 · 0.239 $ | 2/2 · 0.234 $ | 2/2 · 0.229 $ | 2/2 · 0.243 $ | 2/2 · 0.248 $ | 2/2 · 0.113 $ | 2 |
| t07 | T4 | 3/3 · 0.008 $ | 3/3 · 0.069 $ | 3/3 · 0.124 $ | 3/3 · 0.137 $ | 3/3 · 0.147 $ | 3/3 · 0.083 $ | 2/2 · 0.082 $ | 2/2 · 0.090 $ | 2/2 · 0.021 $ | 2/2 · 0.151 $ | 2/2 · 0.139 $ | 2/2 · 0.154 $ | 2/2 · 0.182 $ | 2/2 · 0.303 $ | 2/2 · 0.079 $ | 4 |
| t08 | T4 | 3/3 · 0.004 $ | 3/3 · 0.059 $ | 3/3 · 0.126 $ | 3/3 · 0.128 $ | 3/3 · 0.186 $ | 3/3 · 0.066 $ | 2/2 · 0.058 $ | 2/2 · 0.070 $ | 2/2 · 0.015 $ | 2/2 · 0.139 $ | 2/2 · 0.135 $ | 2/2 · 0.173 $ | 2/2 · 0.231 $ | 2/2 · 0.282 $ | 2/2 · 0.198 $ | 4 |
| t09 | T4 | 2/2 · 0.010 $ | 2/2 · 0.119 $ | 2/2 · 0.241 $ | 2/2 · 0.259 $ | 1/1 · 0.301 $ | 3/3 · 0.104 $ | 2/2 · 0.234 $ | 2/2 · 0.144 $ | 2/2 · 0.022 $ | 2/2 · 0.272 $ | 2/2 · 0.291 $ | 2/2 · 0.319 $ | 2/2 · 0.342 $ | 2/2 · 0.332 $ | 1/1 · 0.649 $ | 4 |
| t10 | T4 | 3/3 · 0.012 $ | 3/3 · 0.116 $ | 3/3 · 0.190 $ | 3/3 · 0.243 $ | 3/3 · 0.217 $ | 3/3 · 0.090 $ | 2/2 · 0.016 $ | 2/2 · 0.023 $ | 2/2 · 0.024 $ | 2/2 · 0.242 $ | 2/2 · 0.198 $ | 2/2 · 0.243 $ | 2/2 · 0.291 $ | 2/2 · 0.188 $ | 2/2 · 0.205 $ | 3 |
| t11 | T4 | 2/2 · 0.028 $ | 2/2 · 0.313 $ | 1/1 · 0.371 $ | 1/1 · 0.443 $ | 1/1 · 0.388 $ | 3/3 · 0.246 $ | 2/2 · 0.447 $ | 2/2 · 0.041 $ | 2/2 · 0.033 $ | 2/2 · 0.538 $ | 2/2 · 0.374 $ | 2/2 · 0.550 $ | 2/2 · 0.654 $ | 2/2 · 0.313 $ | 1/1 · 0.534 $ | 3 |
| t12 | T4 | 3/3 · 0.012 $ | 3/3 · 0.119 $ | 3/3 · 0.241 $ | 3/3 · 0.330 $ | 3/3 · 0.265 $ | 2/2 · 0.141 $ | 2/2 · 0.171 $ | 2/2 · 0.151 $ | 2/2 · 0.021 $ | 2/2 · 0.277 $ | 2/2 · 0.247 $ | 2/2 · 0.316 $ | 2/2 · 0.331 $ | 2/2 · 0.401 $ | 3/3 · 0.129 $ | 4 |

**Oracle** (config fixe la moins chère qui réussit 100 % des essais, tâche par tâche) : t01 → haiku-medium, t02 → haiku-medium, t03 → haiku-medium, t04 → haiku-medium, t05 → haiku-medium, t06 → haiku-medium, t07 → haiku-medium, t08 → haiku-medium, t09 → haiku-medium, t10 → haiku-medium, t11 → haiku-medium, t12 → haiku-medium ; coût moyen 0.008 $ / tâche.

## 3. Économies du routage automatique

| Comparé à | Coût | Tokens | Réussite (routé vs réf.) |
|---|---|---|---|
| routed vs opus-high | -21 % | -7 % | 100 % vs 100 % |
| delegate-sonnet vs opus-high | -26 % | +14 % | 100 % vs 100 % |
| routed vs opus-medium | -9 % | +9 % | 100 % vs 100 % |
| delegate-sonnet vs opus-medium | -15 % | +33 % | 100 % vs 100 % |
| routed vs sonnet-high | +53 % | +3 % | 100 % vs 100 % |
| delegate-sonnet vs sonnet-high | +43 % | +25 % | 100 % vs 100 % |
| routed vs haiku-medium | +1774 % | -36 % | 100 % vs 100 % |
| delegate-sonnet vs haiku-medium | +1647 % | -22 % | 100 % vs 100 % |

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
