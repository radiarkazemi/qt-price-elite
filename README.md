# QT Price — Ultra Pro Max (v1.1)

## Paste this
**`QT-Price-Ultra-Pro-Max.txt`**

Trust **CORE** gate (when to trade) + research-aligned **FVG-reclaim** entry (where to enter).

## What v1.1 fixed
1. **Pine entry now matches the backtest** — hunt FVG *forward* after MSS; confirm = tap + close beyond far gap edge (not bodyFrac).
2. **Defaults = CORE gate** — 15m+1H OTE + score≥65 + killzone + no London flush. Sweep/ADX/excess/disp refinements OFF (FULL-spec starved to n=2).
3. **MSS-close SL bug fixed** — stop uses the sweep extreme, not `close`.

## Honest evidence
| Claim | Reality |
|-------|---------|
| Trust CORE filters | Flipped expectancy **−0.09R → +0.17…+0.30R** on study sample |
| Ultra vs wait-to-level | Directionally better on tiny gated test (n≈3) |
| Ultra vs MSS-close @ high n | **Not proven better** — treat FVG as refined timing, not magic |

Paper **≥30 `ULTRA` labels** on your broker before real size.

## Defaults to keep
- Entry mode: **Ultra FVG reclaim**
- Require 15m+1H OTE, score≥65, KZ, avoid 03:00–08:00 NY
- `ultraMinBodyFrac = 0` (research confirm has no bodyFrac)
- Prefer labels: **`ULTRA BUY` / `ULTRA SELL`**

## Versions
| File | Role |
|------|------|
| **Ultra Pro Max v1.1** | Recommended paste |
| Trust v2.0 | Filters + wait-pullback only |
| v1.7 / v1.7.1 | Preferred base lineage |

## Disclaimer
Past sample ≠ future. GC=F ≠ every XAUUSD broker. No strategy is risk-free.
