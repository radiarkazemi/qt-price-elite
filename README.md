# Orca — DR & ERL Accurate (v2.2)

The recommended script. Built on your best **Accurate v2.1** engine (Dealing Ranges + MTF ERL + clean CISD), with quieter defaults for 1m gold.

## Use this file

**`Orca-DR-ERL-Accurate.txt`** → TradingView Pine Editor → Add to chart.

Use **one** structure/DR script on the chart. Remove QT / old Orca / Sniper overlays first.

## What it does

| Layer | Role |
|--------|------|
| **HTF Dealing Range** | Premium / Discount / EQ from 15m (default) MSS |
| **Chart structure** | MSS lines (BOS optional — noisy on 1m) |
| **CISD** | Only after real opposite impulse + MSS |
| **MTF ERL** | 15m + 1H liquidity by default (1m/5m off) |
| **ORCA BUY / SELL** | Labels when zone aligns + MSS/CISD/ERL rejection |

Look for **`ORCA BUY`** / **`ORCA SELL`** labels (and S/B triangles). MSS lines alone are structure, not entries.

## v2.2 noise / accuracy upgrades (on top of v2.1)

- **Quiet mode** ON — caps ERLs, hides 1m/5m/4H by default
- **Near-price ERL filter** — far levels auto-hide
- **MSS-only structure** by default (BOS off)
- **Circles / zone text OFF** by default
- Stronger min swing / min DR height
- CISD cooldown + dedupe + min impulse
- Status: Struct · Zone · Align (BUY/SELL zone)

## Suggested 1m XAU settings

Keep defaults. If still busy:
- Dealing Range TF → `60`
- Max ERL → `8`
- Min Swing → `1.0`

## Archive

- `archive/Orca-DR-ERL-Accurate-v2.1.*` — your previous best (unchanged)
- `QT-Price-Complete.*` — separate confluence experiment (not required)

## Disclaimer

Educational / research tooling. Validate on your symbol and timeframe.
