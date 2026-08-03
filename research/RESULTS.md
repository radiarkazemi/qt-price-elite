# QT Price — Gold 1m backtest (v1.10)

## Dataset
**7400** GC=F 1m candles

## Case study: 2026-08-03 07:22 New York
User-reported false **SELL**. On GC=F this prints as a **continuation** break when pivot length is short (e.g. 2):

| Feature | 07:22 value | v1.10 min |
|---------|-------------|-----------|
| Close beyond level | **0.15 ATR** | 0.25 |
| Body | **0.37 ATR** | 0.45 |
| Body / range | **0.31** | 0.55 |
| Next 15m | Reversed **+5 ATR** against the short | — |

So it was a tiny pierce, not a real displacement MSS. Price was back above entry by 07:26.

## Actionable MSS filter (unchanged from v1.9)
On 119 raw signals → **6** trades, **0% SL**, **83% TP**, **0%** false-pullback SL.

## Continuation (v1.10)
- Still **OFF** by default
- If enabled: must pass excess / body / body-fraction / ADX gates (blocks 07:22)
- Labels read `CONT ▼` / `CONT ▲` so they are not confused with `TRADE SELL/BUY`

## Paste
**`QT-Price-ERL-Sweep-MSS-v1.10.txt`**
