# QT Price — Complete

Single-file TradingView Pine Script (v6) for ICT-style confluence trading.

## Use this file

**`QT-Price-Complete.txt`** — paste into TradingView → Pine Editor → Add to chart.

Remove every other QT / Sniper / Signal / PRO / Orca indicator from the chart. One script only.

## What’s inside

| Layer | What it does |
|--------|----------------|
| **Core** | ERL sweep → frozen MSS entry |
| **Trend Guard** | Blocks fading into active impulse |
| **Strength** | NORMAL / ◆STRONG / ⚡ELITE scoring |
| **FVG** | Fair Value Gaps (draw + score) |
| **CISD** | Change in State of Delivery |
| **MSS** | Market Structure Shift (core + score weight) |
| **Order Blocks** | Last opposing candle before displacement |
| **Liquidity** | Equal highs/lows zones + sweep context |
| **MTF** | Multi-timeframe bias panel |
| **SL/TP** | On-chart R:R + win-rate dashboard |

## Recommended settings

| Chart | Display mode |
|-------|----------------|
| 1m | `Strong+ only` |
| 5m | `All + dim weak` |
| 15m | `All + dim weak` |

Alerts: prefer **QT STRONG** / **QT ELITE**.

## Archive

Older experiments (Elite, PRO v2.x, Sniper, Signal, Orca) live under `archive/` for reference only.

## Disclaimer

Educational / research tooling. No win-rate is guaranteed. Always validate on your symbol and timeframe.
