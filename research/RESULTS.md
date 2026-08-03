# QT Price v1.6 / v1.7 — Gold 1m backtest

## Exact script
- `QT-Price-ERL-Sweep-MSS-v1.6.pine` / `.txt` — your pasted best code (unchanged logic)
- `QT-Price-ERL-Sweep-MSS-v1.7.pine` / `.txt` — v1.6 + actionable filter to cut false pullback stops

## Data
- Fresh GC=F 1m: `research/xau_1m_last250.csv` (eval **last 200** bars: 2026-08-03 05:44–09:03 ET)
- Longer sample: `research/xau_1m.csv` (~7845 bars) for filter stats

## Last 200 candles (signal engine)

| Time (ET) | Side | Grade | Score | Pullback first? | 30-bar outcome |
|-----------|------|-------|-------|-----------------|----------------|
| 07:33 | BUY | B | 58 | Yes (0.97 ATR adverse first) | TP 1R |
| 08:05 | SELL | A | 78 | Yes (0.70 ATR adverse first) | TP 1R |

Only **2** sweep→MSS signals in that window (plus ~12 continuation marks). Both pulled back first, then still reached 1R — so last-200 alone is too small to tune filters.

## Longer sample (~7.6k bars, 132 signals)

| Metric | Raw v1.6 | Quality pack* | Strict pack† |
|--------|----------|---------------|--------------|
| n | 132 | 9 | 3 |
| Pullback-first | 53% | 44% | 33% |
| False pullback (PB then SL) | 17% | **11%** | **0%** |
| SL within 30 bars | 27% | **11%** | **0%** |
| TP 1R within 30 bars | 27% | **33%** | **67%** |

\*Quality: score≥65, body≥0.35 ATR, MSS excess 0.15–0.8 ATR, sweep≤12 bars, HTF not opposite  
†Strict: score≥72, body≥0.40, excess 0.15–0.7, HTF aligned

### What the false signals look like
After MSS close entry, price often **retraces ≥0.35 ATR against** the trade before continuing. Weak / chased / low-score setups are the ones that then **hit SL**. Strong A/B setups often still work after a shallow pullback.

## v1.7 fix (how we reduce them)
1. **Quality gate** (default ON) — full TRADE only if score≥65, real displacement, not over-chased past the broken level  
2. **Dim weak raw MSS** — architecture kept: signal still exists, just visually quiet  
3. **Entry timing = Wait pullback** (default) — after a quality MSS, wait for an adverse retrace then print **ENTRY** on a confirming candle (instead of chasing the MSS spike)

Toggle `Entry timing → MSS close` to restore classic v1.6 immediate labels on quality signals only.

## Reproduce
```bash
python3 research/backtest_qt_v16.py
```
