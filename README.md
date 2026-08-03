# QT Price — ERL Sweep → MSS (v1.6 → v1.8)

Your best signal script, tested on a **large gold 1m sample**, then tightened against false pullback stops.

## Paste (recommended)

**`QT-Price-ERL-Sweep-MSS-v1.8.txt`** → Pine Editor → Add to chart.

| File | Role |
|------|------|
| `QT-Price-ERL-Sweep-MSS-v1.6.txt` | Exact best code you pasted |
| `QT-Price-ERL-Sweep-MSS-v1.7.txt` | First actionable filter |
| **`QT-Price-ERL-Sweep-MSS-v1.8.txt`** | **Best false-signal reduction** (use this) |

## Backtest (7400 GC=F 1m candles, 119 raw signals)

| | Raw | v1.8 filter |
|--|-----|-------------|
| SL | 37% | **11%** |
| TP 1R | 29% | **56%** |
| False pullback→SL | 24% | **11%** |
| Trades | 119 | 9 |

v1.8 gates: score≥65 · displacement · MSS excess 0.10–0.70 ATR · **ADX≥22**.  
Details: `research/RESULTS.md`.

## Engines
1. Signal — ERL sweep → MSS  
2. Confidence — A+→Weak grade  
3. Continuation — trend BMS  
4. Actionable filter — dims weak setups; only quality prints as TRADE

## Disclaimer
Educational / research tooling.
