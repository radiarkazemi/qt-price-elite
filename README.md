# QT Price Trust v2.0 — real-money research build

## Paste this
**`QT-Price-ERL-Sweep-MSS-Trust-v2.0.txt`**

Built on your preferred **v1.7 Wait-pullback** philosophy, after a hard multi-TF study on **7760 GC=F 1m bars** + 5m/15m/1H features.

## What the research found

| Gate | Expectancy @ 2R | Notes |
|------|-----------------|-------|
| No filter | **−0.09R** | Not tradeable as-is |
| 15m+1H OTE only | **+0.17R** | Strongest single factor |
| Wait-pullback + HTF OTE | **+0.27R** | Preferred live style (n=18) |
| OTE + killzone + score≥65 (MSS close) | **+0.30R** | Strictest (n=13) |
| HTF BOS-only | **−0.43R** | Do **not** use |

Full write-ups: `research/TRUST_STUDY.md`, `research/FAILURE_AUTOPSY.md`

## Trust v2.0 checklist (defaults ON)
1. **15m + 1H premium/discount aligned** (sell=premium both, buy=discount both)
2. Killzone / macro for TRADE/ENTRY
3. Score ≥ 65, sweep quality ≥ 0.50, chase ≤ 0.70 ATR
4. ADX ≥ 18 (chop floor)
5. Avoid 03:00–08:00 NY London-flush window
6. Wait-pullback ENTRY near broken level with body-fraction ≥ 0.55
7. Continuation quality gates (blocks 07:22-style tiny pierces)

## How to use with real money
1. Paper / tiny size until **≥30** TRUST entries on **your** broker feed  
2. Risk **0.25–0.5%** per trade until live stats match the study direction  
3. Trust panel: watch **15m zone / 1H zone** — both must agree with the trade  
4. Prefer **`ENTRY`** (pullback) or **`TRADE`** labels — ignore dim raw MSS  

## Versions
| File | Role |
|------|------|
| **Trust v2.0** | Real-money recommended |
| v1.7 / v1.7.1 | Your preferred base |
| v1.6 | Exact original engines |

## Disclaimer
Past sample ≠ future performance. GC=F ≠ every XAUUSD broker. No strategy is risk-free.
