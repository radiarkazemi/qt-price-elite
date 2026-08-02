# Orca — DR & ERL Accurate (v2.3)

The recommended script. Built on your best **Accurate v2.1** engine (Dealing Ranges + MTF ERL + clean CISD), with quieter defaults for 1m gold and **visible ORCA BUY / SELL labels**.

## Use this file

**`Orca-DR-ERL-Accurate.txt`** → TradingView Pine Editor → Add to chart.

1. Remove old Orca / QT / other structure overlays from the chart first.
2. Paste v2.3 and **Add to chart** (or re-add) so inputs reset.
3. Confirm the status table says **ORCA+ v2.3**.
4. Look for **`ORCA BUY` / `ORCA SELL`** labels and S/B triangles — not the old tiny `MSS +/-` text.

## What it does

| Layer | Role |
|--------|------|
| **HTF Dealing Range** | Premium / Discount / EQ from 15m (default) MSS |
| **Chart structure** | MSS **lines** (BOS optional; MSS text labels OFF by default) |
| **CISD** | Only after real opposite impulse + MSS |
| **MTF ERL** | 15m + 1H liquidity by default (1m/5m off) |
| **ORCA BUY / SELL** | Trade labels when zone aligns + MSS / post-MSS confirm / CISD / ERL rejection |

MSS dashed lines = structure only. **ORCA BUY / ORCA SELL** = entries.

## Why v2.2 showed only lines

1. Hundreds of tiny `MSS +/-` labels filled TradingView’s **500-label cap**, so new `ORCA BUY/SELL` labels never drew.
2. Signal gates required a same-bar body + exact MSS/CISD/ERL hit — too rare on 1m.
3. After a dealing range mitigated, DR bias cleared to 0 → Align stuck on **wait** even in PREMIUM/DISCOUNT.

## v2.3 fixes

- **MSS/BOS text labels OFF** by default (lines stay) — frees label slots for ORCA signals
- Remembers last DR bias after mitigation (Align works)
- Signals on MSS in-zone, plus confirming candles for N bars after MSS
- Softer body gate on MSS bars; shorter cooldown
- Caps how many ORCA labels are kept
- Status table: **ORCA+ v2.3**

## Suggested 1m XAU settings

Keep defaults. If you want the old MSS +/- text back: enable **Show MSS/BOS text labels** (may crowd out signals again).

## Archive

- `archive/Orca-DR-ERL-Accurate-v2.1.*` — your previous best (unchanged)
- `QT-Price-Complete.*` — separate confluence experiment (not required)

## Disclaimer

Educational / research tooling. Validate on your symbol and timeframe.
