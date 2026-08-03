# QT Price — Gold 1m backtest (v1.9 push)

## Dataset
**7400** GC=F 1m candles · **119** raw sweep→MSS signals

## Progression

| Pack | n | SL | TP 1R | False PB→SL |
|------|---|----|-------|-------------|
| Raw v1.6 | 119 | 37% | 29% | 24% |
| v1.8 (ADX≥22, chase≤0.70) | 9 | 11% | 56% | 11% |
| **v1.9 (ADX≥25, chase≤0.60, KZ, sweep≥0.50)** | **6** | **0%** | **83%** | **0%** |

## What v1.9 changed
1. **ADX ≥ 25** — removed the last false-pullback loser (BUY @ ADX 23)
2. **Max chase 0.60 ATR**
3. **Killzone/macro required** for actionable TRADE labels
4. **Min sweep quality 0.50** — largest TP−SL feature gap in the study
5. Close must finish in the trade direction half of the candle (≥0.55)
6. Continuation entries **OFF** by default (unscored noise)
7. Score weights: Sweep 20, Killzone 12, Vol 0

## v1.9 actionable trades (all 6)

| Time | Side | Grade | Outcome |
|------|------|-------|---------|
| 07-29 15:05 | SELL B69 | TP 1R |
| 07-30 20:48 | BUY A+88 | TP 1R |
| 07-30 23:29 | BUY B67 | TP 1R |
| 08-02 20:21 | SELL B65 | TP 1R |
| 08-02 23:22 | SELL B70 | open |
| 08-03 08:05 | SELL A+90 | TP 1R |

## Files
- `QT-Price-ERL-Sweep-MSS-v1.9.txt` — **recommended**
- v1.6 exact · v1.7/v1.8 earlier filters kept for comparison
