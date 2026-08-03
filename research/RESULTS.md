# QT Price — Gold 1m backtest (expanded)

## Dataset
- **`research/xau_1m_large.csv`**: **7400** GC=F 1m candles (2026-07-27 → 2026-08-03)
- Warmup 300 bars → **119** raw sweep→MSS signals evaluated
- Last **500** candles also reported below

## Raw v1.6 (no filter)
| Metric | 7400-bar sample |
|--------|-----------------|
| Signals | 119 |
| Pullback-first | 53% |
| False pullback → SL | **24%** |
| SL | **37%** |
| TP 1R | 29% |

## Filter comparison (same 119)

| Pack | n | SL | TP 1R | False PB |
|------|---|----|-------|----------|
| Raw | 119 | 37% | 29% | 24% |
| v1.7 (score≥65, body, excess 0.15–0.8, sweep≤12) | 10 | 20% | 40% | 20% |
| **v1.8 (score≥65, body≥0.35, excess 0.10–0.70, ADX≥22)** | **9** | **11%** | **56%** | **11%** |

### Key finding
**ADX ≥ 22** was the strongest extra gate. Once quality is this tight, **MSS-close entry beat wait-pullback** (TP 56% vs 44% on the same 9 trades).

## Last 500 candles
6 raw signals; only **1** passed v1.8 (SELL A+ 90 @ 08:05) → TP 1R, no false pullback stop.  
The false SL in that window (05:01 SELL B/60) was correctly filtered (score 60, excess too small).

## Scripts
- `QT-Price-ERL-Sweep-MSS-v1.6.*` — exact original
- `QT-Price-ERL-Sweep-MSS-v1.7.*` — first actionable filter
- **`QT-Price-ERL-Sweep-MSS-v1.8.*` — recommended** (ADX + tighter chase, MSS-close default)

## Reproduce
```bash
python3 research/backtest_qt_v16.py
# large-sample artifacts:
#   research/qt_v16_large_signals.csv
#   research/qt_filter_grid_top.csv
```
