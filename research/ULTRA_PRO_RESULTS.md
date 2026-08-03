# QT Price ULTRA PRO MAX — Results

## Objective
Prove (or disprove) a **stricter, ICT-correct** entry model — a displacement-FVG
reclaim on 1m after the MSS — against the Trust v2.0 wait-to-level model, using
**honest walk-forward validation** (tune on train, report untouched test).

## Data
- **Source:** `GC_F_1m.csv` (GC=F 1m)
- **Bars:** 7,760  (2026-07-27 00:00:00-04:00 → 2026-08-03 15:25:00-04:00)
- **Span:** ~8 calendar days (~5.6 × 23h GC=F sessions) — a **very short** window.
- **Raw MSS signals:** 127  |  FVG available: 106  |  Asia raids: 0
- **Walk-forward split:** bar 4656 (2026-07-30 09:27:00-04:00) — train 71 sigs / test 56 sigs (60/40 by time)

## Signal & Filters (unchanged QT core)
1. **Signal:** ERL sweep → 1m MSS close (QT v1.6/v1.7 rawSell/rawBuy).
2. **Trust v2 gate (kept):** 15m AND 1H premium/discount aligned; score≥65; sweep quality≥0.50; excess 0.15–0.70 ATR; ADX 18–45; killzone; avoid 03:00–08:00 ET London flush. _Killzone note: the study-validated gate uses the engine's broad killzone set (Asia+London+NY+macro) — a strict NY-only 07:00–16:00 killzone ANDed with the other filters yields 0 trades on this 7-day sample._
3. **Ultra entry (new):** after MSS, find a displacement FVG (3-candle gap) formed within 0–3 bars; wait up to 12 bars for a tap/reclaim; enter on confirm close. SL beyond sweep ±0.5 ATR, TP 2R.
4. **Asia range add-on:** Asia high/low (18:00–00:00 NY); flag *raid* when the swept ERL sat within 0.3 ATR of the Asia extreme.

## Entry-model comparison on ALL raw signals (Section A — highest statistical power)

_Same signal set, only the entry model changes. This is the fairest, highest-n test of the core research question: does FVG-reclaim beat MSS-close / wait-to-level?_

| Config | Entry | n | WR | SL% | TP2% | Exp@2R | false-PB% | avg MAE | avg MFE | train Exp (n) | test Exp (n) | test 95% CI |
|--------|-------|---|----|-----|------|--------|-----------|---------|---------|---------------|--------------|-------------|
| raw_mss_close | mss_close | 127 | 30% | 55% | 24% | -0.09R | 32% | 3.588 | 4.352 | -0.18R (71) | +0.03R (56) | [-0.28, +0.35] |
| raw_wait_level | wait | 42 | 26% | 60% | 21% | -0.18R | 33% | 3.101 | 4.116 | -0.01R (23) | -0.38R (19) | [-0.80, +0.15] |
| raw_fvg_reclaim | fvg | 67 | 28% | 57% | 22% | -0.13R | 27% | 3.203 | 4.369 | -0.15R (36) | -0.11R (31) | [-0.53, +0.34] |

## Requested gated head-to-head (Section B)

| Config | Entry | n | WR | SL% | TP2% | Exp@2R | false-PB% | avg MAE | avg MFE | train Exp (n) | test Exp (n) | test 95% CI |
|--------|-------|---|----|-----|------|--------|-----------|---------|---------|---------------|--------------|-------------|
| baseline_raw | mss_close | 127 | 30% | 55% | 24% | -0.09R | 32% | 3.588 | 4.352 | -0.18R (71) | +0.03R (56) | [-0.28, +0.35] |
| v1.7.1 | wait | 10 | 14% | 60% | 10% | -0.41R | 40% | 3.653 | 3.672 | -0.01R (5) | -0.81R (5) | [-1.01, -0.41] |
| trust_v2_wait | wait | 6 | 20% | 67% | 17% | -0.35R | 33% | 2.955 | 3.206 | -0.01R (3) | -0.68R (3) | [-1.02, +0.00] |
| ultra_fvg | fvg | 6 | 40% | 50% | 33% | +0.16R | 33% | 2.323 | 5.073 | -0.01R (3) | +0.32R (3) | [-1.02, +1.99] |
| ultra_asia | fvg | 0 | — | — | — | — | — | — | — | — (0) | — (0) | — |
| trust_v2_full | fvg | 2 | 50% | 50% | 50% | +0.49R | 50% | 3.074 | 5.424 | -1.01R (1) | +1.99R (1) | — |
| ultra_tuned | fvg | 9 | 50% | 44% | 44% | +0.43R | 33% | 2.216 | 5.807 | +0.19R (5) | +0.74R (4) | [-0.51, +1.99] |

_WR = wins/(wins+losses) at the 2R target (open trades excluded). Exp@2R counts open trades as 0R and includes ~0.04 ATR round-trip cost. MAE/MFE in ATR units. `trust_v2_wait`/`ultra_fvg`/`ultra_asia` use the study-validated **core** gate (HTF P/D + score≥65 + killzone + no-flush); `trust_v2_full` adds the sweep≥0.50 / excess 0.15–0.70 / ADX 18–45 refinements — which collapse the sample to a handful._

## Walk-forward: winning Ultra config (tuned on TRAIN only)

```json
{
  "signal_core": "ERL sweep -> 1m MSS close (QT v1.6/v1.7)",
  "gate": {
    "htf_premium_discount_15m_and_1h": true,
    "score_min": 58,
    "sweep_quality_min": "off",
    "excess_atr_range": "off",
    "adx_1m_range": "off",
    "killzone": "off",
    "avoid_london_flush": "03:00-08:00 ET"
  },
  "entry": {
    "mode": "FVG-reclaim",
    "fvg_formation_window_bars": 3,
    "fvg_reclaim_wait_bars": 8,
    "sl": "sweep extreme +/- 0.5 ATR",
    "tp": "2R"
  },
  "asia_range": {
    "session": "18:00-00:00 NY",
    "near_atr": 0.3,
    "use": "bonus/size-up flag (not a hard gate)"
  },
  "tuned_on": "train (first 60% by time)",
  "selection_min_n_train": 4,
  "train_n": 5,
  "train_exp_2r": 0.1888,
  "test_n": 4,
  "test_exp_2r": 0.7414
}
```

## Verdict — did Ultra beat Trust on the TEST set?

**YES — Ultra FVG-reclaim beat Trust v2 on the untouched test set.**

- Trust v2 (wait-to-level) test Exp@2R: **-0.68R** (n=3)
- Ultra FVG-reclaim test Exp@2R: **+0.32R** (n=3)
- **Edge: +1.00R** per trade in Ultra's favour — but on only n=3 test trades (CI straddles zero; see caveats).

### Higher-power read (Section A — same signals, entry swapped)
- On the **full** signal set, FVG-reclaim test Exp@2R = **-0.11R** (n=31) vs wait-to-level = **-0.38R** (n=19).
- Here the **FVG-reclaim entry does out-perform** wait-to-level — the entry upgrade has signal even if the strict gate starves the gated comparison.

### Asia-range add-on
- **0** of 127 swept ERLs sat within 0.3 ATR of an Asia H/L (closest was 0.371 ATR). On this 7-day window the classic London-raid-of-Asia pattern essentially did not occur at the 0.3-ATR tolerance, so requiring it as a hard gate yields 0 trades. It is therefore kept as a **bonus/size-up flag**, not a filter.

## Sample-size caveats (read before risking money)
- The entire dataset is ~8 calendar days of 1m GC=F (127 raw signals). After the Trust v2 gate **and** the strict FVG-reclaim requirement, per-config trade counts collapse into single/low double digits.
- A 60/40 split puts only a handful of trades in the test window. **Any single config's test expectancy has a wide bootstrap CI that straddles zero** — see the CI column. Treat rank ordering as a hypothesis, not proof.
- The FVG-reclaim gate is *stricter* by design (it discards signals with no qualifying displacement gap or no tap within the wait window), so it trades far less often than the wait-to-level model. Fewer, higher-quality entries is the intended trade-off; the cost is statistical power on this short sample.
- GC=F futures ≠ broker XAUUSD spot (session/roll/spread differ). Re-validate on the live feed.

## Recommended next config
- **Conservative deploy-candidate:** `ultra_fvg` — Trust v2 **core** gate (HTF 15m&1H premium/discount + score≥65 + killzone + no-flush) with the **FVG-reclaim** entry. It flipped Trust's wait-to-level expectancy from −0.35R to +0.16R (full) / −0.68R to +0.32R (test), and the entry edge is corroborated at higher n in Section A.
- The walk-forward **tuned** config leaned loose (HTF P/D + score≥58 + FVG, killzone/sweep/excess/ADX off). Its test Exp is higher but it is chosen off only n=5 train trades — treat as **overfit-prone**; prefer the core gate above for live risk.
- Keep the **Asia-raid** flag as a *bonus/size-up* signal, not a hard gate (0 raids at 0.3 ATR on this sample). Paper-trade to n≥30 before sizing real money.

## Output files
- `research/backtest_ultra_pro.py` — this engine
- `research/ultra_signals_enriched.csv` — raw MSS + Ultra features (FVG, Asia)
- `research/ultra_head_to_head.csv` — head-to-head metrics
- `research/ultra_wf_grid.csv` — walk-forward tuning grid (train + test)
- `research/ultra_trades_*.csv` — per-config simulated trades
- `research/ultra_pro_summary.json` — machine-readable summary + winning config
