# QT Price — ERL Sweep → MSS (v1.6 / v1.7)

Your best signal script, checked on gold 1m, then tightened against post-signal pullbacks.

## Paste these

| File | What |
|------|------|
| **`QT-Price-ERL-Sweep-MSS-v1.6.txt`** | Exact best code you pasted (unchanged engines) |
| **`QT-Price-ERL-Sweep-MSS-v1.7.txt`** | Same + filter for false pullback stops (**recommended**) |

TradingView → Pine Editor → paste → Add to chart. Use one QT script at a time.

## Engines (v1.6)

1. **Signal** — ERL sweep → MSS close (always can fire)
2. **Confidence** — A+→Weak grade (never deletes a signal)
3. **Continuation** — same-direction structure breaks (unscored)

## What the gold 1m test showed

- **Last 200** GC=F 1m bars: **2** sweep→MSS signals (BUY B58, SELL A78). Both pulled back first, then hit 1R.
- **~7.6k bars / 132 signals**: 53% pull back first; **27% stop out**. Weak/chased entries drive most of those failures.

Full numbers: `research/RESULTS.md`.

## v1.7 — reduce false pullback signals

Default ON:

- Score ≥ 65, real displacement, MSS not over-chased (≤0.8 ATR past level)
- Weak raw MSS prints **dim**
- **Wait pullback** entry: quality MSS → wait for retrace → **ENTRY** label

Turn the actionable filter off to behave like plain v1.6 labels.

## Research

```bash
python3 research/backtest_qt_v16.py
```

## Disclaimer

Educational / research tooling. Validate on your feed and session.
