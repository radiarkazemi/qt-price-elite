# QT Price — Ultra Pro Max

## Paste this
**`QT-Price-Ultra-Pro-Max.txt`**

Trust filters (when to trade) + **FVG-reclaim entry** (where to enter). Built on your preferred v1.7 Wait-pullback base after a hard MTF study on **7760 GC=F 1m bars**.

## How is this better?

| Layer | What changed | Why it matters |
|-------|--------------|----------------|
| **Trust (filters)** | 15m+1H OTE, KZ, score≥65, ADX, London-flush avoid | Flipped expectancy from **−0.09R → +0.17…+0.30R** on the study sample |
| **Ultra (entry)** | Enter only on **displacement FVG reclaim**, not generic pullback / MSS close | Entry has a structural reason (unfilled gap), tighter fill, clearer invalidation |

Honest caveat: gated Ultra vs Trust walk-forward is **n≈3–6** on ~1 week of data — directionally better on test (+0.32R vs −0.68R), **not** “10× proven.” Design is ICT-correct; sample is small. Paper ≥30 `ULTRA` entries on your broker before real size.

Full write-ups: `research/ULTRA_WHY.md`, `research/ULTRA_PRO_RESULTS.md`, `research/TRUST_STUDY.md`

## Ultra Pro Max defaults
1. Trust gate: 15m + 1H premium/discount aligned
2. Killzone, score ≥ 65, sweep quality ≥ 0.50, ADX ≥ 18
3. Avoid 03:00–08:00 NY (London flush)
4. **Entry mode: Ultra FVG reclaim** (wait ≤12 bars for tap + confirm bodyFrac ≥ 0.55)
5. Fallback modes: Wait pullback / MSS close (inputs)
6. Prefer labels: **`ULTRA BUY` / `ULTRA SELL`** — ignore dim raw MSS

## Versions
| File | Role |
|------|------|
| **Ultra Pro Max** | Recommended paste (Trust + FVG entry) |
| Trust v2.0 | Filters only (Wait-pullback entry) |
| v1.7 / v1.7.1 | Your preferred base |
| v1.6 | Exact original engines |

## How to use with real money
1. Paper / tiny size until **≥30** ULTRA entries on **your** broker feed  
2. Risk **0.25–0.5%** per trade until live stats match study direction  
3. Dashboard: OTE15 + OTE1H must agree with the trade  
4. Trade only **`ULTRA`** (or Trust `ENTRY`/`TRADE` if you fall back)

## Disclaimer
Past sample ≠ future performance. GC=F ≠ every XAUUSD broker. No strategy is risk-free.
