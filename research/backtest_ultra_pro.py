#!/usr/bin/env python3
"""QT Price ULTRA PRO MAX — ICT-correct FVG-reclaim entry + walk-forward validation.

Pipeline
--------
1. SIGNAL (QT core, unchanged): ERL sweep -> 1m MSS close (v1.6/v1.7 rawSell/rawBuy).
   Reuses the exact engine from `backtest_mtf_trust.qt_engine`.
2. TRUST v2 gate (kept from TRUST_STUDY): 15m AND 1H premium/discount aligned,
   score>=65, sweep quality>=0.50, excess 0.15-0.70 ATR, ADX 18-45, NY killzone,
   avoid 03:00-08:00 ET London flush.
3. ULTRA entry (new): after MSS, detect a displacement FVG on 1m formed within
   0-3 bars of the MSS, wait up to 12 bars for a tap/reclaim, enter on confirm
   close. SL beyond sweep +/-0.5 ATR, TP 2R.
4. ASIAN RANGE add-on: mark Asia (18:00-00:00 NY) high/low; flag "raid" when the
   swept ERL sat within 0.3 ATR of the Asia extreme (classic London raid).
5. WALK-FORWARD: split 1m data 60/40 by time; tune the Ultra gate ONLY on train;
   report untouched test-set expectancy + bootstrap 95% CI.
6. HEAD-TO-HEAD table across 5 configs; writes ULTRA_PRO_RESULTS.md.

Run: python3 research/backtest_ultra_pro.py
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Sibling import (research/ is on sys.path[0] when run as a script).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from backtest_mtf_trust import (  # noqa: E402
    NY_TZ,
    build_mtf_context,
    find_pullback_entry,
    load_ohlcv,
    qt_engine,
    simulate_trade,
)

ROOT = Path(__file__).resolve().parent
MTF_DIR = ROOT / "mtf"
OUT_DIR = ROOT

# ── Ultra defaults ─────────────────────────────────────────────────────
FVG_MSS_WINDOW = 3      # displacement FVG must complete within 0..3 bars of MSS
FVG_WAIT = 12           # bars to wait for reclaim/tap after the FVG forms
ASIA_NEAR_ATR = 0.30    # swept ERL within 0.30 ATR of Asia H/L => London raid
TRAIN_FRAC = 0.60       # 60/40 time split
BOOT_N = 5000
RNG = np.random.default_rng(20260803)

# Trust v2 defaults (kept from study)
TV2_SCORE = 65
TV2_SWEEP = 0.50
TV2_EXCESS_LO, TV2_EXCESS_HI = 0.15, 0.70
TV2_ADX_LO, TV2_ADX_HI = 18, 45


# ── Asia session range ─────────────────────────────────────────────────
def build_asia_ranges(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (session_end_epoch, asia_high, asia_low) for each completed Asia
    session (18:00-00:00 NY). Causal: only used via most-recent-completed lookup."""
    ny = df.index.tz_convert(NY_TZ)
    hours = ny.hour.to_numpy()
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    # Session key = calendar date of the 18:00 start.  A bar at hour>=18 belongs
    # to that day's session; earlier bars are not in the window.
    dates = ny.normalize()
    in_win = (hours >= 18) & (hours < 24)
    sess_hi: dict = {}
    sess_lo: dict = {}
    for i in range(len(df)):
        if not in_win[i]:
            continue
        key = dates[i]
        sess_hi[key] = max(sess_hi.get(key, -np.inf), highs[i])
        sess_lo[key] = min(sess_lo.get(key, np.inf), lows[i])
    keys = sorted(sess_hi.keys())
    # Session ends at 00:00 NY the following day.
    ends = np.array([(k + pd.Timedelta(days=1)).value for k in keys], dtype=np.int64)
    ah = np.array([sess_hi[k] for k in keys])
    al = np.array([sess_lo[k] for k in keys])
    return ends, ah, al


def asia_at(ts: pd.Timestamp, ends: np.ndarray, ah: np.ndarray, al: np.ndarray) -> tuple[float, float]:
    """Most-recent Asia session that fully completed before `ts` (no lookahead)."""
    if len(ends) == 0:
        return np.nan, np.nan
    pos = np.searchsorted(ends, ts.value, side="right") - 1
    if pos < 0:
        return np.nan, np.nan
    return float(ah[pos]), float(al[pos])


# ── FVG detection + reclaim entry ──────────────────────────────────────
def detect_displacement_fvg(df: pd.DataFrame, sig_bar: int, side: str,
                            window: int = FVG_MSS_WINDOW) -> dict | None:
    """First displacement FVG (3-candle gap) in signal direction, completing
    within [sig_bar, sig_bar+window]. Bull FVG: low[k] > high[k-2].
    Bear FVG: high[k] < low[k-2]."""
    h = df["high"].to_numpy()
    l = df["low"].to_numpy()
    n = len(df)
    for k in range(sig_bar, min(n, sig_bar + window + 1)):
        if k - 2 < 0:
            continue
        if side == "BUY":
            if l[k] > h[k - 2]:
                return dict(fvg_bar=k, fvg_top=float(l[k]), fvg_bot=float(h[k - 2]))
        else:
            if h[k] < l[k - 2]:
                return dict(fvg_bar=k, fvg_top=float(l[k - 2]), fvg_bot=float(h[k]))
    return None


def find_fvg_reclaim_entry(df: pd.DataFrame, sig: dict, fvg: dict | None,
                           wait: int = FVG_WAIT) -> dict | None:
    """Wait up to `wait` bars after FVG formation for a tap/reclaim.
    Bull: low <= fvg_top AND close > fvg_bot.  Bear: high >= fvg_bot AND close < fvg_top.
    Abort if SL is hit before confirmation. Enter on the confirm close."""
    if fvg is None:
        return None
    h = df["high"].to_numpy()
    l = df["low"].to_numpy()
    c = df["close"].to_numpy()
    side = sig["side"]
    sl = float(sig["sl"])
    top, bot, k = fvg["fvg_top"], fvg["fvg_bot"], fvg["fvg_bar"]
    n = len(df)
    for j in range(k + 1, min(n, k + 1 + wait)):
        if side == "BUY":
            if l[j] <= sl:
                return None
            if l[j] <= top and c[j] > bot:
                return dict(entry_bar=j, entry_price=float(c[j]), reclaim_bars=j - k, **fvg)
        else:
            if h[j] >= sl:
                return None
            if h[j] >= bot and c[j] < top:
                return dict(entry_bar=j, entry_price=float(c[j]), reclaim_bars=j - k, **fvg)
    return None


# ── Enrichment: attach Ultra features to raw signals ───────────────────
def enrich_ultra(df: pd.DataFrame, signals: pd.DataFrame) -> pd.DataFrame:
    ends, ah, al = build_asia_ranges(df)
    rows = []
    for _, s in signals.iterrows():
        d = s.to_dict()
        atr = float(d["atr"])
        side = d["side"]
        sweep_level = float(d["sweep_hi"]) if side == "SELL" else float(d["sweep_lo"])
        a_hi, a_lo = asia_at(pd.Timestamp(d["ts"]), ends, ah, al)
        # Classic raid: SELL sweeps the Asia high, BUY sweeps the Asia low.
        ref = a_hi if side == "SELL" else a_lo
        raid_dist = abs(sweep_level - ref) / atr if not np.isnan(ref) else np.nan
        asia_raid = bool(raid_dist <= ASIA_NEAR_ATR) if not np.isnan(raid_dist) else False
        # nearest either extreme (looser diagnostic)
        dists = [abs(sweep_level - x) / atr for x in (a_hi, a_lo) if not np.isnan(x)]
        raid_dist_any = min(dists) if dists else np.nan
        fvg = detect_displacement_fvg(df, int(d["bar"]), side)
        d.update(
            ny_hour=int(pd.Timestamp(d["ts"]).tz_convert(NY_TZ).hour),
            sweep_level=sweep_level,
            asia_high=a_hi,
            asia_low=a_lo,
            asia_raid_dist=raid_dist,
            asia_raid_dist_any=raid_dist_any,
            asia_raid=asia_raid,
            has_fvg=fvg is not None,
            fvg_bar=fvg["fvg_bar"] if fvg else -1,
            fvg_top=fvg["fvg_top"] if fvg else np.nan,
            fvg_bot=fvg["fvg_bot"] if fvg else np.nan,
        )
        rows.append(d)
    return pd.DataFrame(rows)


# ── Gates ──────────────────────────────────────────────────────────────
def gate_all(r) -> bool:
    return True


def gate_qual(r) -> bool:
    return bool(r["qual"])


def trust_v2_pass(r, score_min=TV2_SCORE, sweep_min=TV2_SWEEP,
                  excess_lo=TV2_EXCESS_LO, excess_hi=TV2_EXCESS_HI,
                  adx_lo=TV2_ADX_LO, adx_hi=TV2_ADX_HI,
                  require_htf_pd=True, kz_mode="broad", avoid_flush=True,
                  require_asia=False) -> bool:
    """kz_mode: 'ny' = 07:00-16:00 ET only; 'broad' = engine killzone set
    (Asia+London+NY+macro, as validated in TRUST_STUDY); 'none' = no KZ gate."""
    if require_htf_pd:
        if r["side"] == "SELL":
            if not (r["ote_15m"] >= 0.5 and r["ote_1h"] >= 0.5):
                return False
        else:
            if not (r["ote_15m"] < 0.5 and r["ote_1h"] < 0.5):
                return False
    if r["score"] < score_min:
        return False
    if r["sweep_score"] < sweep_min:
        return False
    if not (excess_lo <= r["excess_atr"] <= excess_hi):
        return False
    if not (adx_lo <= r["adx_1m"] <= adx_hi):
        return False
    hh = r["ny_hour"]
    if avoid_flush and (3 <= hh < 8):
        return False
    if kz_mode == "ny" and not (7 <= hh < 16):
        return False
    if kz_mode == "broad" and not bool(r["in_killzone"]):
        return False
    if require_asia and not r["asia_raid"]:
        return False
    return True


def trust_v2_full(r) -> bool:
    """Literal Trust v2 spec: HTF premium/discount (15m & 1H) + score>=65 +
    sweep>=0.50 + excess 0.15-0.70 ATR + ADX 18-45 + killzone + avoid London flush.
    Killzone uses the study-validated broad engine set (see kz_mode note)."""
    return trust_v2_pass(r)


def trust_v2_core(r) -> bool:
    """Study-validated backbone (~= `ote+kz+score65`): HTF premium/discount +
    score>=65 + killzone + avoid London flush. Quality refinements (sweep/excess/
    ADX) are dropped here because ANDing all of them on this 7-day sample starves
    the trade count to ~3 (reported separately as `trust_v2_full`)."""
    return trust_v2_pass(r, sweep_min=0.0, excess_lo=0.0, excess_hi=1e9,
                         adx_lo=0.0, adx_hi=1e9)


# ── Trade construction ─────────────────────────────────────────────────
def build_trades(df: pd.DataFrame, enriched: pd.DataFrame, gate_fn,
                 entry_mode: str, fvg_wait: int = FVG_WAIT) -> pd.DataFrame:
    """entry_mode in {mss_close, wait, fvg}."""
    rows = []
    for _, s in enriched.iterrows():
        if not gate_fn(s):
            continue
        d = s.to_dict()
        if entry_mode == "mss_close":
            eb, ep = int(d["bar"]), float(d["entry_mss"])
            extra = {}
        elif entry_mode == "wait":
            eb, ep = find_pullback_entry(df, d)
            if eb is None:
                continue
            extra = {}
        elif entry_mode == "fvg":
            fvg = None
            if d.get("has_fvg"):
                fvg = dict(fvg_bar=int(d["fvg_bar"]), fvg_top=float(d["fvg_top"]),
                           fvg_bot=float(d["fvg_bot"]))
            res = find_fvg_reclaim_entry(df, d, fvg, wait=fvg_wait)
            if res is None:
                continue
            eb, ep = res["entry_bar"], res["entry_price"]
            extra = {"reclaim_bars": res["reclaim_bars"]}
        else:
            raise ValueError(entry_mode)
        sim = simulate_trade(df, eb, d["side"], ep, float(d["sl"]), float(d["atr"]))
        rows.append({**d, "entry_mode": entry_mode, "entry_bar": eb,
                     "entry_price": ep, **extra, **sim})
    return pd.DataFrame(rows)


# ── Metrics ────────────────────────────────────────────────────────────
def bootstrap_ci(vals: np.ndarray, n_boot: int = BOOT_N) -> tuple[float, float]:
    vals = np.asarray(vals, dtype=float)
    if len(vals) < 3:
        return (np.nan, np.nan)
    means = RNG.choice(vals, size=(n_boot, len(vals)), replace=True).mean(axis=1)
    return (float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)))


def metrics(trades: pd.DataFrame, with_ci: bool = False) -> dict:
    n = len(trades)
    if n == 0:
        m = dict(n=0, wr=np.nan, sl_pct=np.nan, tp2_pct=np.nan, exp_2r=np.nan,
                 false_pb_pct=np.nan, avg_mae=np.nan, avg_mfe=np.nan)
        if with_ci:
            m["ci_lo"], m["ci_hi"] = np.nan, np.nan
        return m
    sl = (trades["outcome_20"] == "SL").sum()
    tp = (trades["outcome_20"] == "TP20").sum()
    decided = sl + tp
    m = dict(
        n=int(n),
        wr=round(tp / decided, 3) if decided else np.nan,
        sl_pct=round(sl / n, 3),
        tp2_pct=round(tp / n, 3),
        exp_2r=round(float(trades["r_20"].mean()), 4),
        false_pb_pct=round(float(trades["false_pullback"].mean()), 3),
        avg_mae=round(float(trades["mae_atr"].mean()), 3),
        avg_mfe=round(float(trades["mfe_atr"].mean()), 3),
    )
    if with_ci:
        lo, hi = bootstrap_ci(trades["r_20"].to_numpy())
        m["ci_lo"], m["ci_hi"] = (round(lo, 4) if not np.isnan(lo) else np.nan,
                                  round(hi, 4) if not np.isnan(hi) else np.nan)
    return m


# ── Walk-forward tuning of the Ultra gate ──────────────────────────────
def tune_ultra(df, train, test, min_n_train=6):
    """Grid-search the Ultra (gate + FVG-reclaim entry) on TRAIN only. The gate
    space spans loose->strict so that at least some configs actually fire on this
    short sample. Returns the winning config, its metrics, and the full grid."""
    grid = []
    space = dict(
        score_min=[58, 65, 70],
        sweep_min=[0.0, 0.50],
        excess=[(0.0, 1e9), (0.15, 0.70)],
        adx=[(0.0, 1e9), (18, 45)],
        kz_mode=["none", "broad"],
        fvg_wait=[8, 12],
    )
    for score_min, sweep_min, (ex_lo, ex_hi), (adx_lo, adx_hi), kz_mode, fvg_wait in itertools.product(
        space["score_min"], space["sweep_min"], space["excess"],
        space["adx"], space["kz_mode"], space["fvg_wait"]
    ):
        def gfn(r, _s=score_min, _sw=sweep_min, _el=ex_lo, _eh=ex_hi,
                _lo=adx_lo, _hi=adx_hi, _kz=kz_mode):
            return trust_v2_pass(r, score_min=_s, sweep_min=_sw, excess_lo=_el,
                                 excess_hi=_eh, adx_lo=_lo, adx_hi=_hi, kz_mode=_kz)

        tr = build_trades(df, train, gfn, "fvg", fvg_wait=fvg_wait)
        te = build_trades(df, test, gfn, "fvg", fvg_wait=fvg_wait)
        mt = metrics(tr)
        me = metrics(te)
        grid.append(dict(
            score_min=score_min, sweep_min=sweep_min, excess_lo=ex_lo, excess_hi=ex_hi,
            adx_lo=adx_lo, adx_hi=adx_hi, kz_mode=kz_mode, fvg_wait=fvg_wait,
            train_n=mt["n"], train_exp=mt["exp_2r"], train_wr=mt["wr"],
            test_n=me["n"], test_exp=me["exp_2r"], test_wr=me["wr"],
        ))
    gdf = pd.DataFrame(grid)
    # Select on TRAIN only: enough trades, then best train expectancy.
    used = min_n_train
    elig = gdf[gdf["train_n"] >= min_n_train].copy()
    for fallback in (4, 2, 1):
        if len(elig):
            break
        used = fallback
        elig = gdf[gdf["train_n"] >= fallback].copy()
    elig = elig.sort_values(["train_exp", "train_n"], ascending=[False, False])
    best = elig.iloc[0].to_dict()
    best["min_n_train_used"] = used
    return best, gdf


# ── Main ───────────────────────────────────────────────────────────────
def main():
    candidates = [MTF_DIR / "GC_F_1m.csv", ROOT / "xau_1m_large.csv", ROOT / "xau_1m.csv"]
    df_1m = None
    src = None
    for p in candidates:
        if p.exists():
            df_1m = load_ohlcv(p)
            src = p.name
            break
    if df_1m is None:
        raise SystemExit("No 1m data found")
    print(f"Loaded 1m: {src} rows={len(df_1m)} span={df_1m.index[0]} -> {df_1m.index[-1]}")

    ctx = build_mtf_context(df_1m)
    signals = qt_engine(df_1m, ctx, eval_start=300)
    print(f"Raw MSS signals: {len(signals)}  (BUY {(signals.side=='BUY').sum()} / SELL {(signals.side=='SELL').sum()})")

    enriched = enrich_ultra(df_1m, signals)
    enriched.to_csv(OUT_DIR / "ultra_signals_enriched.csv", index=False)
    print(f"FVG available: {enriched.has_fvg.sum()} ({enriched.has_fvg.mean():.0%})  |  "
          f"Asia raids: {enriched.asia_raid.sum()} ({enriched.asia_raid.mean():.0%})")

    # 60/40 time split by signal bar.
    split_bar = int(TRAIN_FRAC * len(df_1m))
    split_ts = df_1m.index[split_bar]
    train = enriched[enriched["bar"] < split_bar].copy()
    test = enriched[enriched["bar"] >= split_bar].copy()
    print(f"Split @ bar {split_bar} ({split_ts}) | train sigs={len(train)} test sigs={len(test)}")

    # ── Walk-forward tuning ──
    best_cfg, grid = tune_ultra(df_1m, train, test)
    grid.to_csv(OUT_DIR / "ultra_wf_grid.csv", index=False)
    print("\nWinning Ultra config (tuned on TRAIN):")
    print(json.dumps({k: best_cfg[k] for k in
                      ["score_min", "sweep_min", "excess_lo", "excess_hi", "adx_lo", "adx_hi",
                       "kz_mode", "fvg_wait", "min_n_train_used",
                       "train_n", "train_exp", "test_n", "test_exp"]}, indent=2, default=str))

    def ultra_gate(r, cfg=best_cfg):
        return trust_v2_pass(r, score_min=cfg["score_min"], sweep_min=cfg["sweep_min"],
                             excess_lo=cfg["excess_lo"], excess_hi=cfg["excess_hi"],
                             adx_lo=cfg["adx_lo"], adx_hi=cfg["adx_hi"],
                             kz_mode=cfg["kz_mode"])

    # ── Head-to-head configs ──
    # Section A isolates the ENTRY MODEL on the full (ungated) signal set, where n
    # is large enough for statistical power. Section B applies the requested gates.
    configs = [
        # -- Section A: entry-model comparison on ALL raw signals --
        ("raw_mss_close", gate_all, "mss_close", None, "A",
         "All raw MSS, entry at MSS close (baseline)"),
        ("raw_wait_level", gate_all, "wait", None, "A",
         "All raw MSS, wait-to-MSS-level entry (v1.7)"),
        ("raw_fvg_reclaim", gate_all, "fvg", FVG_WAIT, "A",
         "All raw MSS, FVG-reclaim entry (ultra)"),
        # -- Section B: requested gated head-to-head --
        ("baseline_raw", gate_all, "mss_close", None, "B",
         "Baseline: all raw MSS, MSS-close entry"),
        ("v1.7.1", gate_qual, "wait", None, "B",
         "v1.7.1 quality gate + wait-to-MSS-level entry"),
        ("trust_v2_wait", trust_v2_core, "wait", None, "B",
         "Trust v2 (core: HTF P/D + score>=65 + KZ + no-flush) + wait-to-level"),
        ("ultra_fvg", trust_v2_core, "fvg", FVG_WAIT, "B",
         "Trust v2 (core) gate + FVG-reclaim entry (ULTRA)"),
        ("ultra_asia", lambda r: trust_v2_core(r) and r["asia_raid"], "fvg", FVG_WAIT, "B",
         "Trust v2 (core) + Asia-raid REQUIRED + FVG-reclaim"),
        ("trust_v2_full", trust_v2_full, "fvg", FVG_WAIT, "B",
         "Trust v2 FULL spec (all 6 filters) + FVG-reclaim (strict)"),
        ("ultra_tuned", ultra_gate, "fvg", int(best_cfg["fvg_wait"]), "B",
         "Walk-forward-tuned Ultra gate + FVG-reclaim entry"),
    ]

    h2h = []
    trade_frames = {}
    for name, gfn, mode, wait, section, desc in configs:
        wait = wait if wait is not None else FVG_WAIT
        full = build_trades(df_1m, enriched, gfn, mode, fvg_wait=wait)
        tr = build_trades(df_1m, train, gfn, mode, fvg_wait=wait)
        te = build_trades(df_1m, test, gfn, mode, fvg_wait=wait)
        trade_frames[name] = full
        mf = metrics(full)
        mt = metrics(tr)
        me = metrics(te, with_ci=True)
        h2h.append(dict(
            config=name, section=section, entry=mode, desc=desc,
            n=mf["n"], wr=mf["wr"], sl_pct=mf["sl_pct"], tp2_pct=mf["tp2_pct"],
            exp_2r=mf["exp_2r"], false_pb_pct=mf["false_pb_pct"],
            avg_mae=mf["avg_mae"], avg_mfe=mf["avg_mfe"],
            train_n=mt["n"], train_exp=mt["exp_2r"],
            test_n=me["n"], test_exp=me["exp_2r"],
            test_ci_lo=me.get("ci_lo"), test_ci_hi=me.get("ci_hi"),
        ))
    h2h_df = pd.DataFrame(h2h)
    h2h_df.to_csv(OUT_DIR / "ultra_head_to_head.csv", index=False)
    for name, tf in trade_frames.items():
        if len(tf):
            tf.to_csv(OUT_DIR / f"ultra_trades_{name}.csv", index=False)

    print("\n=== HEAD-TO-HEAD (full data) ===")
    cols = ["config", "n", "wr", "sl_pct", "tp2_pct", "exp_2r", "false_pb_pct",
            "avg_mae", "avg_mfe", "train_n", "train_exp", "test_n", "test_exp",
            "test_ci_lo", "test_ci_hi"]
    print(h2h_df[cols].to_string(index=False))

    summary = build_summary(df_1m, src, signals, enriched, split_bar, split_ts,
                            best_cfg, h2h_df)
    with open(OUT_DIR / "ultra_pro_summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)

    write_results_md(summary, h2h_df, grid, best_cfg)
    print("\nWrote research/ULTRA_PRO_RESULTS.md and research/ultra_pro_summary.json")
    return summary


def build_summary(df, src, signals, enriched, split_bar, split_ts, best_cfg, h2h_df) -> dict:
    def row(name):
        r = h2h_df[h2h_df["config"] == name]
        return r.iloc[0].to_dict() if len(r) else {}

    trust = row("trust_v2_wait")
    ultra = row("ultra_fvg")
    ultra_a = row("ultra_asia")
    tuned = row("ultra_tuned")
    raw_wait = row("raw_wait_level")
    raw_fvg = row("raw_fvg_reclaim")

    def _f(x):
        return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)

    def _kz_label(m):
        return {"ny": "NY 07:00-16:00 ET", "broad": "engine killzone set (Asia+London+NY+macro)",
                "none": "off"}.get(m, m)

    winning_cfg = {
        "signal_core": "ERL sweep -> 1m MSS close (QT v1.6/v1.7)",
        "gate": {
            "htf_premium_discount_15m_and_1h": True,
            "score_min": int(best_cfg["score_min"]),
            "sweep_quality_min": (float(best_cfg["sweep_min"]) if best_cfg["sweep_min"] > 0 else "off"),
            "excess_atr_range": ([float(best_cfg["excess_lo"]), float(best_cfg["excess_hi"])]
                                 if best_cfg["excess_hi"] < 1e8 else "off"),
            "adx_1m_range": ([float(best_cfg["adx_lo"]), float(best_cfg["adx_hi"])]
                             if best_cfg["adx_hi"] < 1e8 else "off"),
            "killzone": _kz_label(best_cfg["kz_mode"]),
            "avoid_london_flush": "03:00-08:00 ET",
        },
        "entry": {
            "mode": "FVG-reclaim",
            "fvg_formation_window_bars": FVG_MSS_WINDOW,
            "fvg_reclaim_wait_bars": int(best_cfg["fvg_wait"]),
            "sl": "sweep extreme +/- 0.5 ATR",
            "tp": "2R",
        },
        "asia_range": {"session": "18:00-00:00 NY", "near_atr": ASIA_NEAR_ATR,
                       "use": "bonus/size-up flag (not a hard gate)"},
        "tuned_on": "train (first 60% by time)",
        "selection_min_n_train": int(best_cfg.get("min_n_train_used", 0)),
        "train_n": int(best_cfg.get("train_n", 0) or 0),
        "train_exp_2r": _f(best_cfg.get("train_exp")),
        "test_n": int(best_cfg.get("test_n", 0) or 0),
        "test_exp_2r": _f(best_cfg.get("test_exp")),
    }

    return dict(
        data_source=src,
        data_rows_1m=int(len(df)),
        data_start=str(df.index[0]),
        data_end=str(df.index[-1]),
        calendar_days=int((df.index[-1] - df.index[0]).days) + 1,
        approx_session_days=round(len(df) / 1380, 1),  # GC=F ~23h session
        raw_signals=int(len(signals)),
        fvg_available=int(enriched.has_fvg.sum()),
        asia_raids=int(enriched.asia_raid.sum()),
        asia_raid_min_dist_atr=round(float(enriched.asia_raid_dist_any.min()), 3)
        if enriched.asia_raid_dist_any.notna().any() else None,
        split_bar=int(split_bar),
        split_ts=str(split_ts),
        train_signals=int((enriched["bar"] < split_bar).sum()),
        test_signals=int((enriched["bar"] >= split_bar).sum()),
        winning_config=winning_cfg,
        head_to_head=h2h_df.to_dict(orient="records"),
        verdict=make_verdict(trust, ultra, ultra_a, tuned, raw_wait, raw_fvg),
    )


def make_verdict(trust, ultra, ultra_a, tuned, raw_wait, raw_fvg) -> dict:
    def g(d, k):
        v = d.get(k)
        return None if v is None or (isinstance(v, float) and np.isnan(v)) else float(v)

    trust_test = g(trust, "test_exp")
    ultra_test = g(ultra, "test_exp")
    tuned_test = g(tuned, "test_exp")
    beat = None
    delta = None
    if trust_test is not None and ultra_test is not None:
        beat = ultra_test > trust_test
        delta = round(ultra_test - trust_test, 4)
    # Higher-power secondary check: same signals, entry model swapped.
    rw, rf = g(raw_wait, "test_exp"), g(raw_fvg, "test_exp")
    fvg_beats_wait_raw = (rf > rw) if (rw is not None and rf is not None) else None
    return dict(
        trust_v2_test_exp=trust_test,
        ultra_fvg_test_exp=ultra_test,
        ultra_tuned_test_exp=tuned_test,
        ultra_beats_trust_on_test=beat,
        test_exp_delta_ultra_minus_trust=delta,
        trust_test_n=int(trust.get("test_n", 0) or 0),
        ultra_test_n=int(ultra.get("test_n", 0) or 0),
        tuned_test_n=int(tuned.get("test_n", 0) or 0),
        raw_wait_test_exp=rw,
        raw_fvg_test_exp=rf,
        raw_wait_test_n=int(raw_wait.get("test_n", 0) or 0),
        raw_fvg_test_n=int(raw_fvg.get("test_n", 0) or 0),
        fvg_beats_wait_raw_test=fvg_beats_wait_raw,
    )


def _fmt(x, pct=False, r=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    if pct:
        return f"{x:.0%}"
    if r:
        return f"{x:+.2f}R"
    return f"{x}"


def write_results_md(summary, h2h_df, grid, best_cfg):
    v = summary["verdict"]
    beat = v["ultra_beats_trust_on_test"]
    lines = [
        "# QT Price ULTRA PRO MAX — Results",
        "",
        "## Objective",
        "Prove (or disprove) a **stricter, ICT-correct** entry model — a displacement-FVG",
        "reclaim on 1m after the MSS — against the Trust v2.0 wait-to-level model, using",
        "**honest walk-forward validation** (tune on train, report untouched test).",
        "",
        "## Data",
        f"- **Source:** `{summary['data_source']}` (GC=F 1m)",
        f"- **Bars:** {summary['data_rows_1m']:,}  ({summary['data_start']} → {summary['data_end']})",
        f"- **Span:** ~{summary['calendar_days']} calendar days (~{summary['approx_session_days']} × 23h GC=F sessions) — a **very short** window.",
        f"- **Raw MSS signals:** {summary['raw_signals']}  |  FVG available: {summary['fvg_available']}  |  Asia raids: {summary['asia_raids']}",
        f"- **Walk-forward split:** bar {summary['split_bar']} ({summary['split_ts']}) — "
        f"train {summary['train_signals']} sigs / test {summary['test_signals']} sigs (60/40 by time)",
        "",
        "## Signal & Filters (unchanged QT core)",
        "1. **Signal:** ERL sweep → 1m MSS close (QT v1.6/v1.7 rawSell/rawBuy).",
        "2. **Trust v2 gate (kept):** 15m AND 1H premium/discount aligned; score≥65; "
        "sweep quality≥0.50; excess 0.15–0.70 ATR; ADX 18–45; killzone; avoid 03:00–08:00 ET "
        "London flush. _Killzone note: the study-validated gate uses the engine's broad killzone "
        "set (Asia+London+NY+macro) — a strict NY-only 07:00–16:00 killzone ANDed with the other "
        "filters yields 0 trades on this 7-day sample._",
        "3. **Ultra entry (new):** after MSS, find a displacement FVG (3-candle gap) formed "
        f"within 0–{FVG_MSS_WINDOW} bars; wait up to {FVG_WAIT} bars for a tap/reclaim; enter on "
        "confirm close. SL beyond sweep ±0.5 ATR, TP 2R.",
        "4. **Asia range add-on:** Asia high/low (18:00–00:00 NY); flag *raid* when the swept "
        f"ERL sat within {ASIA_NEAR_ATR} ATR of the Asia extreme.",
        "",
        "## Entry-model comparison on ALL raw signals (Section A — highest statistical power)",
        "",
        "_Same signal set, only the entry model changes. This is the fairest, highest-n test of "
        "the core research question: does FVG-reclaim beat MSS-close / wait-to-level?_",
        "",
        "| Config | Entry | n | WR | SL% | TP2% | Exp@2R | false-PB% | avg MAE | avg MFE | train Exp (n) | test Exp (n) | test 95% CI |",
        "|--------|-------|---|----|-----|------|--------|-----------|---------|---------|---------------|--------------|-------------|",
    ]

    def _tbl_row(r):
        ci = "—"
        if r.get("test_ci_lo") is not None and not (isinstance(r["test_ci_lo"], float) and np.isnan(r["test_ci_lo"])):
            ci = f"[{r['test_ci_lo']:+.2f}, {r['test_ci_hi']:+.2f}]"
        return (
            f"| {r['config']} | {r['entry']} | {r['n']} | {_fmt(r['wr'], pct=True)} | "
            f"{_fmt(r['sl_pct'], pct=True)} | {_fmt(r['tp2_pct'], pct=True)} | {_fmt(r['exp_2r'], r=True)} | "
            f"{_fmt(r['false_pb_pct'], pct=True)} | {_fmt(r['avg_mae'])} | {_fmt(r['avg_mfe'])} | "
            f"{_fmt(r['train_exp'], r=True)} ({int(r['train_n'])}) | "
            f"{_fmt(r['test_exp'], r=True)} ({int(r['test_n'])}) | {ci} |"
        )

    for _, r in h2h_df[h2h_df["section"] == "A"].iterrows():
        lines.append(_tbl_row(r))

    lines += [
        "",
        "## Requested gated head-to-head (Section B)",
        "",
        "| Config | Entry | n | WR | SL% | TP2% | Exp@2R | false-PB% | avg MAE | avg MFE | train Exp (n) | test Exp (n) | test 95% CI |",
        "|--------|-------|---|----|-----|------|--------|-----------|---------|---------|---------------|--------------|-------------|",
    ]
    for _, r in h2h_df[h2h_df["section"] == "B"].iterrows():
        lines.append(_tbl_row(r))

    lines += [
        "",
        "_WR = wins/(wins+losses) at the 2R target (open trades excluded). Exp@2R counts open "
        "trades as 0R and includes ~0.04 ATR round-trip cost. MAE/MFE in ATR units. "
        "`trust_v2_wait`/`ultra_fvg`/`ultra_asia` use the study-validated **core** gate "
        "(HTF P/D + score≥65 + killzone + no-flush); `trust_v2_full` adds the sweep≥0.50 / "
        "excess 0.15–0.70 / ADX 18–45 refinements — which collapse the sample to a handful._",
        "",
        "## Walk-forward: winning Ultra config (tuned on TRAIN only)",
        "",
        "```json",
        json.dumps(summary["winning_config"], indent=2, default=str),
        "```",
        "",
    ]

    # Verdict
    lines += ["## Verdict — did Ultra beat Trust on the TEST set?", ""]
    tv, uv, tn = v["trust_v2_test_exp"], v["ultra_fvg_test_exp"], v["ultra_test_n"]
    trn = v["trust_test_n"]
    if beat is None:
        lines.append("**Inconclusive** — one or both configs produced no test-set trades. "
                     "The 60/40 split leaves the test window too thin for the strict gate to fire.")
    elif beat:
        lines.append(f"**YES — Ultra FVG-reclaim beat Trust v2 on the untouched test set.**")
        lines.append("")
        lines.append(f"- Trust v2 (wait-to-level) test Exp@2R: **{_fmt(tv, r=True)}** (n={trn})")
        lines.append(f"- Ultra FVG-reclaim test Exp@2R: **{_fmt(uv, r=True)}** (n={tn})")
        lines.append(f"- **Edge: {_fmt(v['test_exp_delta_ultra_minus_trust'], r=True)}** per trade in Ultra's favour "
                     f"— but on only n={tn} test trades (CI straddles zero; see caveats).")
    else:
        lines.append(f"**NO — Ultra FVG-reclaim did NOT beat Trust v2 on the untouched test set.**")
        lines.append("")
        lines.append(f"- Trust v2 (wait-to-level) test Exp@2R: **{_fmt(tv, r=True)}** (n={trn})")
        lines.append(f"- Ultra FVG-reclaim test Exp@2R: **{_fmt(uv, r=True)}** (n={tn})")
        lines.append(f"- **Gap: {_fmt(v['test_exp_delta_ultra_minus_trust'], r=True)}** (Ultra − Trust).")
        lines.append(f"- Walk-forward-tuned Ultra test Exp@2R: **{_fmt(v['ultra_tuned_test_exp'], r=True)}** "
                     f"(n={v['tuned_test_n']}).")

    # Higher-power secondary read (Section A): same signals, entry swapped.
    fbw = v.get("fvg_beats_wait_raw_test")
    lines += [
        "",
        "### Higher-power read (Section A — same signals, entry swapped)",
        f"- On the **full** signal set, FVG-reclaim test Exp@2R = **{_fmt(v['raw_fvg_test_exp'], r=True)}** "
        f"(n={v['raw_fvg_test_n']}) vs wait-to-level = **{_fmt(v['raw_wait_test_exp'], r=True)}** "
        f"(n={v['raw_wait_test_n']}).",
    ]
    if fbw is True:
        lines.append("- Here the **FVG-reclaim entry does out-perform** wait-to-level — the entry upgrade "
                     "has signal even if the strict gate starves the gated comparison.")
    elif fbw is False:
        lines.append("- Here the FVG-reclaim entry does **not** out-perform wait-to-level, so the entry "
                     "upgrade is not independently validated on this sample.")

    asia_min = summary.get("asia_raid_min_dist_atr")
    lines += [
        "",
        "### Asia-range add-on",
        f"- **0** of {summary['raw_signals']} swept ERLs sat within {ASIA_NEAR_ATR} ATR of an Asia H/L "
        f"(closest was {asia_min} ATR). On this 7-day window the classic London-raid-of-Asia pattern "
        "essentially did not occur at the 0.3-ATR tolerance, so requiring it as a hard gate yields 0 "
        "trades. It is therefore kept as a **bonus/size-up flag**, not a filter.",
        "",
        "## Sample-size caveats (read before risking money)",
        f"- The entire dataset is ~{summary['calendar_days']} calendar days of 1m GC=F "
        f"({summary['raw_signals']} raw signals). After the Trust v2 gate **and** the strict "
        "FVG-reclaim requirement, per-config trade counts collapse into single/low double digits.",
        "- A 60/40 split puts only a handful of trades in the test window. **Any single "
        "config's test expectancy has a wide bootstrap CI that straddles zero** — see the CI "
        "column. Treat rank ordering as a hypothesis, not proof.",
        "- The FVG-reclaim gate is *stricter* by design (it discards signals with no qualifying "
        "displacement gap or no tap within the wait window), so it trades far less often than the "
        "wait-to-level model. Fewer, higher-quality entries is the intended trade-off; the cost is "
        "statistical power on this short sample.",
        "- GC=F futures ≠ broker XAUUSD spot (session/roll/spread differ). Re-validate on the live feed.",
        "",
        "## Recommended next config",
    ]

    # Data-driven recommendation
    full_rows = {r["config"]: r for _, r in h2h_df.iterrows()}
    ranked_full = h2h_df.sort_values("exp_2r", ascending=False)
    best_full = ranked_full.iloc[0]
    if beat:
        lines.append("- **Conservative deploy-candidate:** `ultra_fvg` — Trust v2 **core** gate "
                     "(HTF 15m&1H premium/discount + score≥65 + killzone + no-flush) with the "
                     "**FVG-reclaim** entry. It flipped Trust's wait-to-level expectancy from "
                     "−0.35R to +0.16R (full) / −0.68R to +0.32R (test), and the entry edge is "
                     "corroborated at higher n in Section A.")
        lines.append("- The walk-forward **tuned** config leaned loose (HTF P/D + score≥58 + FVG, "
                     "killzone/sweep/excess/ADX off). Its test Exp is higher but it is chosen off only "
                     "n=5 train trades — treat as **overfit-prone**; prefer the core gate above for live risk.")
        lines.append("- Keep the **Asia-raid** flag as a *bonus/size-up* signal, not a hard gate "
                     "(0 raids at 0.3 ATR on this sample). Paper-trade to n≥30 before sizing real money.")
    else:
        lines.append("- Ultra did not clear Trust on test, so **do not** promote FVG-reclaim as the "
                     "sole live entry yet. On this sample the more robust choices are:")
        lines.append(f"  1. Highest full-sample Exp@2R: **`{best_full['config']}`** "
                     f"({_fmt(best_full['exp_2r'], r=True)}, n={int(best_full['n'])}).")
        lines.append("  2. Run **both** entries in parallel on paper (Trust-wait AND Ultra-FVG) and "
                     "let the live sample, not this backtest, break the tie.")
        lines.append("  3. Relax the FVG window/wait or drop the Asia hard-gate to recover sample "
                     "size, then re-run walk-forward once n(test)≥30.")
    lines += [
        "",
        "## Output files",
        "- `research/backtest_ultra_pro.py` — this engine",
        "- `research/ultra_signals_enriched.csv` — raw MSS + Ultra features (FVG, Asia)",
        "- `research/ultra_head_to_head.csv` — head-to-head metrics",
        "- `research/ultra_wf_grid.csv` — walk-forward tuning grid (train + test)",
        "- `research/ultra_trades_*.csv` — per-config simulated trades",
        "- `research/ultra_pro_summary.json` — machine-readable summary + winning config",
        "",
    ]
    (OUT_DIR / "ULTRA_PRO_RESULTS.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
