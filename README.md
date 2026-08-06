# QT Price — Ultra Pro Max (v1.2)

## Paste this
**`QT-Price-Ultra-Pro-Max.txt`**

Raw (commit-safe): use the latest file on branch `cursor/qt-price-v16-pullback-8f4e`.

## What’s new in v1.2 (Orca fractals)
| Piece | Use for signals? | Default |
|-------|------------------|---------|
| **Fractal 50% mid (15m+1H)** | Yes — alternate premium/discount source | Off (Lookback stays default) |
| **Fractal bias HH/HL vs LH/LL** | Maybe — optional gate only | **OFF** (HTF structure hurt −0.43R) |
| Circle markers / all TF mids | Visual only | 15m+1H lines optional |

**Inputs → Fractal MTF (Orca)**
- Premium/Discount source: `Lookback (Trust study)` | `Fractal 50%` | `Both must agree`
- Start with **Lookback** (validated). Paper-test **Fractal 50%** or **Both** next.
- Keep **Require fractal bias** OFF unless intentionally testing.

## Core (unchanged defaults)
Trust CORE: 15m+1H OTE + score≥65 + KZ + no London flush  
Entry: Ultra FVG reclaim (research-aligned)

## Disclaimer
Fractal layer is **unvalidated**. Paper ≥30 `ULTRA` labels before real size.
