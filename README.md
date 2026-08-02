# QT Price — Complete v2

Single-file TradingView Pine Script (v6) for ICT-style confluence trading.

## Use this file

**`QT-Price-Complete.txt`** — paste into TradingView → Pine Editor → Add to chart.

Remove every other QT / Sniper / Signal / PRO / Orca indicator from the chart. One script only.

## Signal pipeline

```
Pivot ERL → Liquidity sweep arms side → (optional) reclaim
    → Close breaks frozen MSS (+ displacement)
    → Impulse / HTF / MTF / risk filters
    → Score → NORMAL / ◆STRONG / ⚡ELITE
```

With **Confirm signals on bar close** enabled (default), entries do not repaint.

## What’s inside

| Layer | What it does |
|--------|----------------|
| **Core** | ERL sweep → frozen MSS entry (optional reclaim) |
| **Trend Guard** | Blocks fading into active impulse |
| **Strength** | NORMAL / ◆STRONG / ⚡ELITE scoring |
| **FVG** | Fair Value Gaps (draw + score) |
| **CISD** | Change in State of Delivery |
| **MSS** | Market Structure Shift (core + score weight) |
| **Order Blocks** | Last opposing candle before displacement |
| **Liquidity** | Equal highs/lows zones; swept levels expire |
| **MTF** | Multi-timeframe bias panel |
| **SL/TP** | On-chart R:R + honest win-rate dashboard |

## v2 quality upgrades

- Non-repainting mode via bar-close confirmation
- ICT-correct optional **reclaim-before-MSS** gate
- Invalid MSS levels rejected (wrong side of swept ERL)
- Same-bar buy/sell conflict → higher score wins
- Hard HTF fade block on by default
- ELITE uses **hard ICT hits** only (near-LQ alone does not count)
- SL distance sanity (min/max ATR) before a signal prints
- Trade manager: resolve TP/SL before new entries; replacements no longer corrupt WR
- `useStructTrend` actually affects the score

## Important

**CISD / FVG / OB boxes are NOT trade signals.**  
Real entries are labeled **`QT BUY` / `QT SELL` / `QT STRONG` / `QT ELITE`** only.

Default **Clean chart** hides ICT drawings so the chart is not flooded with CISD markers.

## Backtest note (XAU 1m)

Loose early-reclaim defaults printed ~278 trades/week at **~36% WR** (negative expectancy).  
Quality gates (0.9 ATR anti-chase, 5-bar window, 0.25 sweep, 0.45 body) cut that to ~39 trades at **~54% WR** on the same sample. See `research/RESULTS.md`.

## Recommended settings

| Chart | Display mode |
|-------|----------------|
| 1m | `All + dim weak` + Clean chart ON + Auto-tune ON |
| 5m | `All + dim weak` + Clean chart ON |
| 15m | `Strong+ only` if you want fewer prints |

You should see:
- orange ERL lines
- `ARMED↑/↓` when a sweep is waiting for MSS
- **`QT BUY` / `QT SELL`** when entry triggers
- `×filt` ghosts when a setup was blocked

Alerts: prefer **QT STRONG** / **QT ELITE**.

## Archive

Older experiments (Elite, PRO v2.x, Sniper, Signal, Orca) live under `archive/` for reference only.

## Disclaimer

Educational / research tooling. No win-rate is guaranteed. Always validate on your symbol and timeframe.
