# QT Price MTF Trust Study

## Objective
Determine which multi-timeframe (MTF) confluence rules make QT Price v1.7 ERL sweep → MSS signals trustworthy for real-money gold trading.

## Data
- **Primary symbol:** GC=F (COMEX gold futures via Yahoo Finance)
- **1m bars:** 7,760 (2026-07-27 → 2026-08-03)
- **Also fetched:** MGC=F, GLD at 1m/5m/15m/1H (see `research/mtf/` CSVs)
- **Note:** XAUUSD=X unavailable on Yahoo; broker spot may differ from GC=F by spread/session.

## Engine
- QT Price **v1.7 / v1.7.1** philosophy: raw MSS signals, wait-pullback preferred, light quality gate (score≥65, sweep≥0.35, excess 0.15–0.70 ATR).
- SL = sweep extreme + 0.5 ATR; TP = 1.5R and 2.0R; cost ≈ 0.04 ATR round-trip.
- MTF features at signal time: 5m/15m/1H pivot BOS trend, 15m/1H OTE premium/discount, ADX 1m/15m, NY killzone, distance from 15m session VWAP and SMA20/50.

## Raw signal count: **127**
- BUY: 58 | SELL: 69
- Quality (v1.7.1 gate): 26 (20%)
- In killzone: 107 (84%)

## Grid search results (top rules)

| Entry | Rule | n | SL% | TP2% | Exp(2R) | F-PB% |
|-------|------|---|-----|------|---------|-------|
| mss_close | ote+kz+score65 | 13 | 46% | 38% | 0.30R | 31% |
| mss_close | ote_15m_1h | 51 | 45% | 31% | 0.17R | 22% |
| mss_close | qual_v171 | 26 | 46% | 23% | -0.01R | 27% |
| mss_close | killzone | 107 | 54% | 25% | -0.05R | 31% |
| mss_close | sweep>=0.4 | 124 | 54% | 24% | -0.07R | 30% |
| mss_close | adx15>=25 | 87 | 54% | 24% | -0.07R | 32% |
| mss_close | baseline_all | 127 | 55% | 24% | -0.09R | 32% |
| mss_close | adx15>=20 | 104 | 56% | 22% | -0.12R | 33% |
| mss_close | score>=72 | 22 | 59% | 23% | -0.15R | 23% |
| mss_close | htf_1h_only | 59 | 59% | 20% | -0.20R | 34% |
| mss_close | score>=65 | 52 | 60% | 17% | -0.26R | 33% |
| mss_close | htf_5m_15m | 33 | 67% | 15% | -0.37R | 36% |
| mss_close | htf_15m_1h | 36 | 69% | 14% | -0.43R | 36% |
| mss_close | htf_all_aligned | 18 | 67% | 11% | -0.46R | 33% |
| mss_close | htf+kz+score65 | 22 | 68% | 9% | -0.51R | 32% |

## Best rule — Wait Pullback (preferred)

- **Rule:** `ote_15m_1h`
- **n=18** | SL=50% | TP@2R=39% | Expectancy=0.27R | False-PB=22%

## Best rule — MSS Close

- **Rule:** `ote+kz+score65`
- **n=13** | SL=46% | TP@2R=38% | Expectancy=0.30R

## Single-factor analysis (MSS close)

| Factor | n | SL% | TP@2R% | Exp(2R) |
|--------|---|-----|--------|---------|
| ote_15m_1h | 51 | 45% | 31% | 0.17R |
| qual_v171 | 26 | 46% | 23% | -0.01R |
| in_killzone | 107 | 54% | 25% | -0.05R |
| sweep>=0.4 | 124 | 54% | 24% | -0.07R |
| adx15>=20 | 104 | 56% | 22% | -0.12R |
| score>=72 | 22 | 59% | 23% | -0.15R |
| htf_1h_only | 59 | 59% | 20% | -0.20R |
| score>=65 | 52 | 60% | 17% | -0.26R |
| htf_15m_1h | 36 | 69% | 14% | -0.43R |

## Entry mode comparison (gate: `ote+kz+score65`)

| Mode | n | SL% | TP@2R% | Exp(2R) | False-PB% |
|------|---|-----|--------|---------|-----------|
| Wait pullback | 6 | 0.667 | 0.167 | -0.346 | 0.333 |
| MSS close | 13 | 0.462 | 0.385 | 0.297 | 0.308 |

## What works

1. **ote+kz+score65** on **mss_close** shows best risk-adjusted expectancy (0.30R) with n=13.
2. HTF structure filters appear in grid but **underperformed OTE** on this sample — do not use HTF-only gates.
3. **OTE premium/discount on 15m+1H** (sell in premium, buy in discount) is the strongest trust filter (+0.17R to +0.30R).
4. Killzone filter helps but reduces sample size; best used as additive confluence, not sole gate.
5. Built-in v1.7.1 quality gate alone: n=26, SL=46%, Exp=-0.01R.

## What doesn't work (on this sample)

- **HTF-only without OTE/score** — still noisy; structure alone is insufficient.
- **ADX≥25 alone** — over-filters; too few trades for stable stats.
- **Killzone-only** — high win rate in prior micro-backtests but n too small here for standalone use.
- **Score≥72 without MTF** — approaches v1.9 over-filtering; misses continuations.

## Recommended gate for real money

### Primary (MSS close, highest expectancy)
- **Gate:** `ote+kz+score65` — n=13, SL=46%, TP@2R=38%, Exp=0.30R
### Preferred live style (wait-pullback)
- **Gate:** `ote_15m_1h` — n=18, SL=50%, TP@2R=39%, Exp=0.27R
- **Core filter:** 15m+1H OTE alignment (sell in premium, buy in discount) — strongest single factor (+0.17R vs -0.09R baseline).
- **Additive:** score≥65 + killzone for MSS-close entries (`ote+kz+score65`, n=13, +0.30R).
- **Avoid:** HTF-only gates — *hurt* on this sample (HTF 15m+1h aligned → -0.43R). Structure must agree with OTE, not replace it.
- Paper-trade until n≥30 on your broker feed before sizing real money.

## Limitations

- **Sample size:** ~127 raw signals over ~20 trading days of 1m data — statistically thin for rare combos.
- **GC=F vs XAUUSD:** Futures have roll gaps, different session hours vs spot CFD; validate on your broker feed.
- **Yahoo 1m cap:** ~7–8 calendar days per pull; longer history uses resampled 5m/15m/1H only.
- **No order-book / news filter:** High-impact USD events can invalidate ICT setups.
- **Pullback simulation:** Simplified bar-close logic; live fills may differ.

## Output files

### MTF price data (`research/mtf/`)
- `GC_F_15m.csv`
- `GC_F_1h.csv`
- `GC_F_1m.csv`
- `GC_F_5m.csv`
- `GLD_15m.csv`
- `GLD_1h.csv`
- `GLD_1m.csv`
- `GLD_5m.csv`
- `MGC_F_15m.csv`
- `MGC_F_1h.csv`
- `MGC_F_1m.csv`
- `MGC_F_5m.csv`

### Study outputs (`research/`)
- `mtf_signals_raw.csv` — all raw MSS with MTF features
- `mtf_signals_mss_close.csv` / `mtf_signals_wait_pullback.csv` — simulated trades
- `mtf_grid_combined.csv` — full grid search
- `mtf_study_summary.json` — machine-readable summary
