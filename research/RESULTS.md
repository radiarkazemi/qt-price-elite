# XAU 1m backtest (GC=F via Yahoo, ~7845 one-minute bars)

Proxy for spot gold microstructure. Same price zone as the live chart (~4010–4180).

## Baseline (previous Pine early defaults)

| Slice | Trades | Win rate | Expectancy (R) |
|------|--------|----------|----------------|
| last 200 | 6 | 33.3% | -0.17 |
| last 500 | 20 | 35.0% | -0.13 |
| full week | 278 | 36.0% | -0.10 |

Matches the live dashboard (~38–41% WR): **too many weak reclaim signals**.

## Quality gates that improved results

| Gate | Value |
|------|-------|
| Anti-chase max extension | **0.9 ATR** (was 1.6) |
| Entry window | **5 bars** (was 10–12) |
| Min sweep depth | **0.25 ATR** |
| Min reclaim beyond ERL | **0.08 ATR** |
| Min body/range | **0.45** |
| Cooldown | **8 bars** |
| TP R:R | **1.2** |

### quality_A results

| Slice | Trades | Win rate | Expectancy (R) |
|------|--------|----------|----------------|
| last 200 | 3 | 66.7% | +0.47 |
| last 500 | 5 | 60.0% | +0.32 |
| full week | 39 | 53.8% | +0.19 |

Fewer signals, much less noise. Still not a guaranteed edge — validate live on your broker feed.

## Reproduce

```bash
python3 research/backtest_qt.py
```
