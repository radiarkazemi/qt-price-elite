# QT Price — Ultra Pro Max (v1.4)

## Paste
https://raw.githubusercontent.com/radiarkazemi/qt-price-elite/COMMIT/QT-Price-Ultra-Pro-Max.txt  
Header must say **`v1.4`**.

## NFP — honest answer
You **cannot** know the NFP buy/sell direction 1 minute early. The number is embargoed until **08:30 NY**. Anyone claiming otherwise is guessing.

What v1.4 **does**:
- Detects **1st Friday 08:30 NY**
- Warns as the window opens + ~1m before (**DIR UNKNOWN**)
- Marks the print bar
- Optionally **blocks Ultra entries** 2m before → 15m after (default) so you don’t chase the spike / fake CONT into it
- Flags pre-news **coil** (ATR compression) as context only — not a buy signal

**How to trade NFP with this:** flatten into the warn → stand aside for the print → after the block window, trade only fresh **`ULTRA`** reclaim setups in the *post*-NFP structure.

## Profiles
**Core → Instrument profile:** `Gold (XAU)` (default) or `Nasdaq (NDX/NQ)`.
