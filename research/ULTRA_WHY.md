# Why Ultra Pro Max is Better than Trust v2.0 — Design Analysis

> **v1.1 note:** The Pine script now matches the researched Python entry rule
> (forward FVG hunt + far-edge confirm). Defaults are the Trust **CORE** gate,
> not the FULL-spec stack that collapsed to n=2. See `ULTRA_PRO_RESULTS.md`.


## What Trust v2.0 Got Right

Trust v2.0 made a single decisive architectural improvement: it moved the
trading decision upstream, to the point where the **macro context is known**.
By requiring 15m AND 1H premium/discount alignment before accepting any signal,
it ensures you only sell into institutional supply and only buy from institutional
demand — not random mid-range noise. Adding the ADX floor, sweep quality
minimum, and London-flush avoidance built a checklist that explains the setup's
validity in terms of measurable, non-curve-fit filters. This is genuinely better
than the unfiltered baseline.

## What Trust v2.0 Did Not Fix

Trust v2.0 inherits its entry model from v1.7 and v1.7.1: enter at the MSS
close, or wait for a generic "pullback toward the broken level." Both of these
share the same structural weakness — **they accept entry anywhere in the post-
MSS range**, as long as enough time has passed and price has retraced some
amount. That is a position-sizing policy disguised as an entry rule.

Consider what happens in practice:

1. Price sweeps a high ERL, then reverses and closes below the last swing low
   (the MSS). Trust v2.0 fires and — in "Wait pullback" mode — arms a
   pullback state waiting for any candle that:
   - Has moved at least 0.35 ATR against the trade direction, AND
   - Comes within 0.50 ATR of the broken level, AND
   - Closes with a 0.55 body fraction.

   These conditions describe **a retrace of arbitrary shape** with a confirming
   close. There is no requirement that the retrace is *into a structural void
   left by the displacement*. Price could retrace into a zone of prior support,
   or into a fair-value area, or into meaningless mid-air space — the pullback
   engine treats all of these identically. The algorithm has no awareness of
   *why* price should pause or reverse at the entry point.

2. MSS-close mode is even blunter: it enters immediately at the candle that
   broke the level, before any retrace at all. The only protection is the Trust
   filters and the stop behind the sweep high.

## What Ultra Fixes

Ultra introduces a **micro-structural entry requirement**: the displacement move
that caused the MSS must have left behind a Fair Value Gap (a 3-candle gap where
`high[n] < low[n+2]` for bearish, `low[n] > high[n+2]` for bullish). This FVG
is not incidental. It exists because the displacement candle moved *so fast and
so decisively* that it skipped over a range of prices. Institutionally, that
range represents unfilled orders. The FVG is a real structural artifact of the
move — a visible "scar" that the algorithm left when it committed.

Ultra arms that zone and waits. The entry fires only when:

1. Price retraces **back into the FVG zone** — signalling that the market is
   offering a fill at the same price range where the displacement was born.
2. The retracing candle **closes in the trade direction** with a body fraction
   ≥ 0.55 — confirming that the FVG zone acted as resistance (for shorts) or
   support (for longs) and that price is re-accelerating away from it.

This is qualitatively different from a generic pullback. The retracement is not
just "some retrace that reached near the MSS level" — it is a **return to and
rejection from a specific structural void** that the displacement created. The
confirmation candle is not just "a candle in the right direction" — it is
evidence of institutional resistance or support at the *exact price range* where
the fast money entered.

## Design Consequences

**Fewer but higher-conviction entries.** Ultra will skip signals where no FVG
formed (the displacement was gradual, not impulsive), and will also skip signals
where the FVG zone is never revisited (price kept trending, never offering a
refined entry). This is the intended behavior. Fewer entries means more
selectivity, not more missed opportunities — a setup without a FVG is a weaker
setup.

**Entry timing is tighter.** Trust v2.0 in Wait-pullback mode can fill anywhere
within 0.50 ATR of the broken level over 8 bars. Ultra fills only inside the
FVG zone — a much narrower price range, typically 0.2–0.5 ATR wide. Tighter
entry = smaller stop distance from the FVG midpoint to the stop behind the sweep
extreme = better R:R from the same SL placement.

**The entry has a structural invalidation.** Trust v2.0's pullback expires after
N bars or if the SL is swept. Ultra adds a third invalidation: if the FVG zone
is not revisited within `ultraWaitBars`, the signal expires without entry. This
is correct — an FVG that is never returned to in 12 bars is evidence that the
move was too fast to offer a refined entry, and the original MSS-close entry
would have been the only option (which Ultra deliberately omits in favour of
discipline).

**The Trust filters stay unchanged.** Ultra does not weaken or replace any Trust
v2.0 gate. It adds one more requirement on top: not just "is the macro context
right?" but also "did the displacement leave a structural gap, and is price now
confirming it?" This is additive quality improvement, not a trade-off against
signal count.

## Why This Matters More Than Any Backtest Number

Trust v2.0's filters are statistically validated on 7760 bars of GC=F 1m data.
Ultra's entry model is theoretically grounded in ICT displacement mechanics.
Both arguments are important, but the ICT mechanical argument is the more
durable one: the FVG reclaim works *because* of what FVGs represent
(displacement + unfilled orders + institutional reference point), not because of
a historical correlation on one dataset. When market conditions change, the
mechanical argument stays valid; the statistical argument may need updating.

The Trust filters tell you the market is in the right state to trade.
The Ultra engine tells you the market has shown you exactly where to enter.
Together, they answer both halves of the real-money trading question.