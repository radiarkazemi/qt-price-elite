# QT Price — ERL Sweep → MSS (v1.9)

Best signal script + hard false-signal reduction from a **7400-bar gold 1m** study.

## Paste this

**`QT-Price-ERL-Sweep-MSS-v1.9.txt`** → TradingView Pine Editor → Add to chart.

Look for **`TRADE BUY` / `TRADE SELL`** (actionable). Dim labels are weak raw MSS kept for context.

## Results (7400 GC=F 1m candles)

| | Raw | v1.8 | **v1.9** |
|--|-----|------|----------|
| SL | 37% | 11% | **0%** |
| TP 1R | 29% | 56% | **83%** |
| False pullback→SL | 24% | 11% | **0%** |
| Trades | 119 | 9 | 6 |

## v1.9 gates
Score≥65 · displacement · chase≤0.60 ATR · **ADX≥25** · **killzone** · sweep quality≥0.50 · close in-direction

Continuation marks default **OFF**. Details: `research/RESULTS.md`.

## Versions
| File | Notes |
|------|-------|
| v1.6 | Exact original you pasted |
| v1.7–v1.8 | Earlier filter passes |
| **v1.9** | Current best |

## Disclaimer
Educational / research. Past sample ≠ future performance.
