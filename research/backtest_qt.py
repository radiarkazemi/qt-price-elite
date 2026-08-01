#!/usr/bin/env python3
"""Backtest QT-style early-reclaim logic on XAU 1m candles."""
from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
import pandas as pd

DF = pd.read_csv("/workspace/research/xau_1m.csv")


def atr_series(df: pd.DataFrame, n: int = 14) -> np.ndarray:
    h, l, c = df["high"].to_numpy(), df["low"].to_numpy(), df["close"].to_numpy()
    prev = np.roll(c, 1)
    prev[0] = c[0]
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev), np.abs(l - prev)))
    atr = pd.Series(tr).rolling(n, min_periods=1).mean().to_numpy()
    return atr


def pivothigh(h: np.ndarray, left: int, right: int) -> np.ndarray:
    out = np.full_like(h, np.nan, dtype=float)
    for i in range(left, len(h) - right):
        w = h[i - left : i + right + 1]
        if h[i] == np.max(w) and np.sum(w == h[i]) == 1:
            out[i + right] = h[i]  # confirm on bar i+right (Pine behavior)
    return out


def pivotlow(l: np.ndarray, left: int, right: int) -> np.ndarray:
    out = np.full_like(l, np.nan, dtype=float)
    for i in range(left, len(l) - right):
        w = l[i - left : i + right + 1]
        if l[i] == np.min(w) and np.sum(w == l[i]) == 1:
            out[i + right] = l[i]
    return out


@dataclass
class Params:
    piv: int = 3
    min_swing: float = 0.20
    disp_min: float = 0.10
    max_ext: float = 1.60
    entry_window: int = 10
    cd: int = 3
    rr: float = 1.5
    sl_buff: float = 0.25
    normal_score: float = 35
    # quality gates under test
    need_bear_candle: bool = True
    min_sweep_atr: float = 0.0
    require_reclaim_depth: float = 0.0  # close must be this * ATR beyond ERL
    max_signals_mode: str = "early"  # early only
    use_session_proxy: bool = False
    block_counter_impulse: bool = False
    min_body_frac: float = 0.0
    one_trade: bool = True
    cooldown_after_sl: int = 3


def run(df: pd.DataFrame, p: Params, start: int = 0, n: int | None = None) -> dict:
    if n is None:
        n = len(df)
    end = min(len(df), start + n)
    o = df["open"].to_numpy()
    h = df["high"].to_numpy()
    l = df["low"].to_numpy()
    c = df["close"].to_numpy()
    atr = atr_series(df)

    ph_raw = pivothigh(h, p.piv, p.piv)
    pl_raw = pivotlow(l, p.piv, p.piv)

    h_levels: list[float] = []
    l_levels: list[float] = []
    last_h = np.nan
    last_l = np.nan

    arm_s = False
    arm_l = False
    rec_s = False
    rec_l = False
    arm_sb = 0
    arm_lb = 0
    sw_hi = np.nan
    sw_lo = np.nan
    erl_s = np.nan
    erl_l = np.nan

    last_sig = -10**9
    lock_until = -1
    trades = []
    open_tr = None

    for i in range(start, end):
        a = max(atr[i], 1e-9)
        body = abs(c[i] - o[i])
        rng = max(h[i] - l[i], 1e-9)
        body_frac = body / rng
        disp_ok = p.disp_min <= 0 or body >= p.disp_min * a

        # resolve open trade on this bar first
        if open_tr is not None:
            long = open_tr["long"]
            hit_tp = h[i] >= open_tr["tp"] if long else l[i] <= open_tr["tp"]
            hit_sl = l[i] <= open_tr["sl"] if long else h[i] >= open_tr["sl"]
            if hit_tp and hit_sl:
                # conservative: SL first if both
                hit_tp = False
            if hit_tp:
                open_tr["result"] = 1
                trades.append(open_tr)
                open_tr = None
            elif hit_sl:
                open_tr["result"] = -1
                trades.append(open_tr)
                lock_until = i + p.cooldown_after_sl
                open_tr = None

        # confirm pivots
        if not np.isnan(ph_raw[i]):
            ph = ph_raw[i]
            if np.isnan(last_l) or abs(ph - last_l) >= p.min_swing * a:
                last_h = ph
                h_levels.append(ph)
                if len(h_levels) > 15:
                    h_levels.pop(0)
        if not np.isnan(pl_raw[i]):
            pl = pl_raw[i]
            if np.isnan(last_h) or abs(last_h - pl) >= p.min_swing * a:
                last_l = pl
                l_levels.append(pl)
                if len(l_levels) > 15:
                    l_levels.pop(0)

        # sweeps
        kept_h = []
        for px in h_levels:
            if h[i] > px:
                first = not arm_s
                sw_hi = h[i] if first else max(sw_hi, h[i])
                erl_s = px if np.isnan(erl_s) else min(erl_s, px)
                arm_s = True
                rec_s = False
                arm_sb = i
            else:
                kept_h.append(px)
        h_levels = kept_h

        kept_l = []
        for px in l_levels:
            if l[i] < px:
                first = not arm_l
                sw_lo = l[i] if first else min(sw_lo, l[i])
                erl_l = px if np.isnan(erl_l) else max(erl_l, px)
                arm_l = True
                rec_l = False
                arm_lb = i
            else:
                kept_l.append(px)
        l_levels = kept_l

        if arm_s and not rec_s and not np.isnan(erl_s) and c[i] < erl_s:
            rec_s = True
        if arm_l and not rec_l and not np.isnan(erl_l) and c[i] > erl_l:
            rec_l = True

        # expire early window
        if arm_s and i - arm_sb > p.entry_window:
            arm_s = rec_s = False
            sw_hi = erl_s = np.nan
        if arm_l and i - arm_lb > p.entry_window:
            arm_l = rec_l = False
            sw_lo = erl_l = np.nan

        ext_s = (sw_hi - c[i]) / a if arm_s and not np.isnan(sw_hi) else 0.0
        ext_l = (c[i] - sw_lo) / a if arm_l and not np.isnan(sw_lo) else 0.0
        not_late_s = ext_s <= p.max_ext
        not_late_l = ext_l <= p.max_ext
        in_win_s = arm_s and i - arm_sb <= p.entry_window
        in_win_l = arm_l and i - arm_lb <= p.entry_window

        sweep_depth_s = (sw_hi - erl_s) / a if arm_s and not np.isnan(erl_s) else 0.0
        sweep_depth_l = (erl_l - sw_lo) / a if arm_l and not np.isnan(erl_l) else 0.0
        reclaim_depth_s = (erl_s - c[i]) / a if arm_s and not np.isnan(erl_s) else 0.0
        reclaim_depth_l = (c[i] - erl_l) / a if arm_l and not np.isnan(erl_l) else 0.0

        candle_ok_s = (not p.need_bear_candle or c[i] < o[i]) and body_frac >= p.min_body_frac
        candle_ok_l = (not p.need_bear_candle or c[i] > o[i]) and body_frac >= p.min_body_frac

        early_sell = (
            arm_s and rec_s and not np.isnan(erl_s) and c[i] < erl_s and disp_ok
            and not_late_s and in_win_s and candle_ok_s
            and sweep_depth_s >= p.min_sweep_atr
            and reclaim_depth_s >= p.require_reclaim_depth
        )
        early_buy = (
            arm_l and rec_l and not np.isnan(erl_l) and c[i] > erl_l and disp_ok
            and not_late_l and in_win_l and candle_ok_l
            and sweep_depth_l >= p.min_sweep_atr
            and reclaim_depth_l >= p.require_reclaim_depth
        )

        gap_ok = (i - last_sig) >= p.cd and i > lock_until
        if p.one_trade and open_tr is not None:
            gap_ok = False

        # crude impulse
        look = 12
        if i >= look:
            net = c[i] - c[i - look]
            up = net > 0.55 * a or c[i] > np.max(c[i - look : i])
            dn = net < -0.55 * a or c[i] < np.min(c[i - look : i])
        else:
            up = dn = False
        if p.block_counter_impulse:
            if early_sell and up:
                early_sell = False
            if early_buy and dn:
                early_buy = False

        # prefer higher extension quality: if both, skip both (conflict)
        if early_sell and early_buy:
            early_sell = early_buy = False

        def open_trade(is_sell: bool):
            nonlocal last_sig, open_tr, arm_s, arm_l, rec_s, rec_l, sw_hi, sw_lo, erl_s, erl_l
            en = c[i]
            if is_sell:
                sl = (sw_hi if not np.isnan(sw_hi) else h[i]) + p.sl_buff * a
                risk = sl - en
                if risk <= 0:
                    return
                tp = en - p.rr * risk
            else:
                sl = (sw_lo if not np.isnan(sw_lo) else l[i]) - p.sl_buff * a
                risk = en - sl
                if risk <= 0:
                    return
                tp = en + p.rr * risk
            open_tr = {
                "i": i,
                "long": not is_sell,
                "en": en,
                "sl": sl,
                "tp": tp,
                "ext": ext_s if is_sell else ext_l,
                "sweep": sweep_depth_s if is_sell else sweep_depth_l,
            }
            last_sig = i
            if is_sell:
                arm_s = rec_s = False
                sw_hi = erl_s = np.nan
            else:
                arm_l = rec_l = False
                sw_lo = erl_l = np.nan

        if early_sell and gap_ok:
            open_trade(True)
        elif early_buy and gap_ok:
            open_trade(False)

    if open_tr is not None:
        # unfinished
        open_tr["result"] = 0
        trades.append(open_tr)

    closed = [t for t in trades if t["result"] != 0]
    wins = sum(1 for t in closed if t["result"] == 1)
    losses = sum(1 for t in closed if t["result"] == -1)
    n_closed = len(closed)
    wr = 100.0 * wins / n_closed if n_closed else float("nan")
    # expectancy in R
    exp_r = (wins * p.rr - losses * 1.0) / n_closed if n_closed else float("nan")
    sells = sum(1 for t in closed if not t["long"])
    buys = sum(1 for t in closed if t["long"])
    return {
        "n": n_closed,
        "wins": wins,
        "losses": losses,
        "wr": wr,
        "exp_r": exp_r,
        "buys": buys,
        "sells": sells,
        "params": p,
    }


def main():
    df = DF
    # focus last 500 bars + also full week
    slices = {
        "last200": (max(0, len(df) - 200), 200),
        "last500": (max(0, len(df) - 500), 500),
        "full": (0, len(df)),
    }

    baseline = Params()
    print("=== BASELINE (current Pine early defaults) ===")
    for name, (s, n) in slices.items():
        r = run(df, baseline, s, n)
        print(f"{name:8} n={r['n']:4} WR={r['wr']:5.1f}%  E[R]={r['exp_r']:+.3f}  B/S={r['buys']}/{r['sells']}")

    # grid search quality gates
    grid = {
        "max_ext": [0.8, 1.0, 1.2, 1.6],
        "entry_window": [5, 7, 10],
        "min_sweep_atr": [0.0, 0.15, 0.25, 0.35],
        "require_reclaim_depth": [0.0, 0.05, 0.10, 0.15],
        "min_body_frac": [0.0, 0.45, 0.55],
        "cd": [3, 6, 10],
        "rr": [1.2, 1.5],
    }

    print("\n=== GRID (last500) — top expectancy ===")
    results = []
    # reduced combinatorial: iterate thoughtfully
    for max_ext, entry_window, min_sweep, recl_d, body_f, cd, rr in itertools.product(
        grid["max_ext"],
        grid["entry_window"],
        grid["min_sweep_atr"],
        grid["require_reclaim_depth"],
        grid["min_body_frac"],
        grid["cd"],
        grid["rr"],
    ):
        p = Params(
            max_ext=max_ext,
            entry_window=entry_window,
            min_sweep_atr=min_sweep,
            require_reclaim_depth=recl_d,
            min_body_frac=body_f,
            cd=cd,
            rr=rr,
        )
        r = run(df, p, max(0, len(df) - 500), 500)
        if r["n"] >= 8:
            results.append(r)

    results.sort(key=lambda x: (x["exp_r"], x["wr"]), reverse=True)
    for r in results[:15]:
        p = r["params"]
        print(
            f"WR={r['wr']:5.1f}% E[R]={r['exp_r']:+.3f} n={r['n']:3} "
            f"ext={p.max_ext} win={p.entry_window} sw={p.min_sweep_atr} "
            f"rd={p.require_reclaim_depth} body={p.min_body_frac} cd={p.cd} rr={p.rr}"
        )

    print("\n=== GRID top on last200 ===")
    results2 = []
    for max_ext, entry_window, min_sweep, recl_d, body_f, cd, rr in itertools.product(
        [0.8, 1.0, 1.2],
        [5, 7],
        [0.15, 0.25, 0.35],
        [0.05, 0.10, 0.15],
        [0.45, 0.55],
        [6, 10],
        [1.2, 1.5],
    ):
        p = Params(
            max_ext=max_ext,
            entry_window=entry_window,
            min_sweep_atr=min_sweep,
            require_reclaim_depth=recl_d,
            min_body_frac=body_f,
            cd=cd,
            rr=rr,
        )
        r = run(df, p, max(0, len(df) - 200), 200)
        if r["n"] >= 5:
            results2.append(r)
    results2.sort(key=lambda x: (x["exp_r"], x["wr"]), reverse=True)
    for r in results2[:12]:
        p = r["params"]
        print(
            f"WR={r['wr']:5.1f}% E[R]={r['exp_r']:+.3f} n={r['n']:3} "
            f"ext={p.max_ext} win={p.entry_window} sw={p.min_sweep_atr} "
            f"rd={p.require_reclaim_depth} body={p.min_body_frac} cd={p.cd} rr={p.rr}"
        )

    # validate best on full week
    if results:
        best = results[0]["params"]
        print("\n=== BEST(last500) validated ===")
        for name, (s, n) in slices.items():
            r = run(df, best, s, n)
            print(f"{name:8} n={r['n']:4} WR={r['wr']:5.1f}%  E[R]={r['exp_r']:+.3f}  B/S={r['buys']}/{r['sells']}")


if __name__ == "__main__":
    main()
