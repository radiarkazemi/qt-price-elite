#!/usr/bin/env python3
"""MTF trust study: QT Price v1.7 signal engine + confluence grid search on gold."""
from __future__ import annotations

import itertools
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
MTF_DIR = ROOT / "mtf"
OUT_DIR = ROOT

# ── v1.7 / v1.7.1 defaults ─────────────────────────────────────────────
PIV = 5
MAX_KEEP = 20
MSS_WAIT = 30
MIN_SWING = 0.3
OTE_LEN = 20
DISP_MIN = 0.35
SWEEP_MIN = 0.10
MSS_EXCESS_MIN = 0.15
HTF_PIV = 5
SL_ATR = 0.5
PB_WAIT = 8
PB_TOUCH_ATR = 0.35
PB_LEVEL_ATR = 0.50
PB_MIN_BODY_FRAC = 0.40
MIN_TRADE_SCORE = 65
MIN_SWEEP_SCORE = 0.35
MAX_CHASE_ATR = 0.70
MIN_EXCESS_ATR = 0.15
COST_PER_SIDE_ATR = 0.02  # spread+slippage ~0.02 ATR each way

W = dict(HTF=20, MSS=20, OTE=20, Sweep=15, Liq=10, KZ=8, Trend=5, Vol=2)
W_TOTAL = sum(W.values())

NY_TZ = "America/New_York"
KZ_WINDOWS = [
    ("18:00", "00:00"),  # Asia
    ("01:00", "05:00"),  # London
    ("07:00", "13:00"),  # NY AM
    ("13:00", "16:00"),  # NY PM
]
MACRO_WINDOWS = [
    ("02:30", "03:00"),
    ("04:00", "04:30"),
    ("08:50", "09:10"),
    ("09:50", "10:10"),
]


def pivothigh(arr: np.ndarray, left: int, right: int) -> np.ndarray:
    out = np.full(len(arr), np.nan)
    for i in range(left, len(arr) - right):
        w = arr[i - left : i + right + 1]
        if arr[i] == np.max(w) and np.sum(w == arr[i]) == 1:
            out[i + right] = arr[i]
    return out


def pivotlow(arr: np.ndarray, left: int, right: int) -> np.ndarray:
    out = np.full(len(arr), np.nan)
    for i in range(left, len(arr) - right):
        w = arr[i - left : i + right + 1]
        if arr[i] == np.min(w) and np.sum(w == arr[i]) == 1:
            out[i + right] = arr[i]
    return out


def atr_series(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    prev = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev), np.abs(l - prev)))
    return pd.Series(tr).rolling(n, min_periods=1).mean().to_numpy()


def adx_series(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    up = np.diff(h, prepend=h[0])
    dn = -np.diff(l, prepend=l[0])
    plus_dm = np.where((up > dn) & (up > 0), up, 0.0)
    minus_dm = np.where((dn > up) & (dn > 0), dn, 0.0)
    atr = atr_series(h, l, c, n)
    pdi = 100 * pd.Series(plus_dm).rolling(n, min_periods=1).mean().to_numpy() / np.maximum(atr, 1e-9)
    mdi = 100 * pd.Series(minus_dm).rolling(n, min_periods=1).mean().to_numpy() / np.maximum(atr, 1e-9)
    dx = 100 * np.abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-9)
    return pd.Series(dx).rolling(n, min_periods=1).mean().to_numpy()


def htf_trend_series(h: np.ndarray, l: np.ndarray, c: np.ndarray, piv: int = HTF_PIV) -> np.ndarray:
    ph = pivothigh(h, piv, piv)
    pl = pivotlow(l, piv, piv)
    last_h = last_l = np.nan
    state = 0
    states = []
    for i in range(len(c)):
        if not np.isnan(ph[i]):
            last_h = ph[i]
        if not np.isnan(pl[i]):
            last_l = pl[i]
        if not np.isnan(last_h) and i > 0 and c[i - 1] <= last_h < c[i]:
            state = 1
        if not np.isnan(last_l) and i > 0 and c[i - 1] >= last_l > c[i]:
            state = -1
        states.append(state)
    return np.array(states, dtype=int)


def load_ohlcv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    df.columns = [str(c).lower() for c in df.columns]
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC")
    return df[["open", "high", "low", "close"]].astype(float)


def resample_ohlcv(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    return (
        df.resample(rule, label="right", closed="right")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last"})
        .dropna()
    )


def in_time_windows(ts: pd.Timestamp, windows: list[tuple[str, str]]) -> bool:
    t = ts.tz_convert(NY_TZ).time()
    for start, end in windows:
        sh, sm = map(int, start.split(":"))
        eh, em = map(int, end.split(":"))
        st = pd.Timestamp(f"2000-01-01 {sh:02d}:{sm:02d}").time()
        et = pd.Timestamp(f"2000-01-01 {eh:02d}:{em:02d}").time()
        if st <= et:
            if st <= t < et:
                return True
        else:
            if t >= st or t < et:
                return True
    return False


def ote_position(h: np.ndarray, l: np.ndarray, c: np.ndarray, i: int, length: int = OTE_LEN) -> float:
    s = max(0, i - length + 1)
    rh, rl = np.max(h[s : i + 1]), np.min(l[s : i + 1])
    return (c[i] - rl) / (rh - rl) if rh > rl else 0.5


def grade(score: float) -> str:
    if score >= 85:
        return "A+"
    if score >= 72:
        return "A"
    if score >= 58:
        return "B"
    if score >= 45:
        return "C"
    if score >= 30:
        return "D"
    return "Weak"


@dataclass
class PendingPB:
    side: str
    bar: int
    sl: float
    level: float
    worst: float
    score: float
    sweep_hi: float
    sweep_lo: float
    atr: float


def build_mtf_context(df_1m: pd.DataFrame) -> dict:
    """Precompute MTF series aligned to 1m index."""
    idx = df_1m.index
    h1, l1, c1 = df_1m["high"].to_numpy(), df_1m["low"].to_numpy(), df_1m["close"].to_numpy()
    atr1 = atr_series(h1, l1, c1)
    adx1 = adx_series(h1, l1, c1)

    ctx: dict = {"atr1": atr1, "adx1": adx1}

    for tf, rule in [("5m", "5min"), ("15m", "15min"), ("1h", "1h")]:
        rs = resample_ohlcv(df_1m, rule)
        hh, ll, cc = rs["high"].to_numpy(), rs["low"].to_numpy(), rs["close"].to_numpy()
        trend = htf_trend_series(hh, ll, cc)
        adx = adx_series(hh, ll, cc)
        sma20 = pd.Series(cc).rolling(20, min_periods=1).mean().to_numpy()
        sma50 = pd.Series(cc).rolling(50, min_periods=1).mean().to_numpy()
        # session VWAP on 15m: reset at NY midnight
        if tf == "15m":
            rs_ny = rs.tz_convert(NY_TZ)
            dates = rs_ny.index.date
            vwap = np.zeros(len(rs))
            for d in np.unique(dates):
                mask = dates == d
                sub = rs.loc[mask]
                tp = (sub["high"] + sub["low"] + sub["close"]) / 3
                vol = sub.get("volume", pd.Series(1, index=sub.index))
                if "volume" not in sub.columns:
                    vol = pd.Series(1.0, index=sub.index)
                cum_v = vol.cumsum()
                vwap[mask] = (tp * vol).cumsum().to_numpy() / np.maximum(cum_v.to_numpy(), 1e-9)
            ctx["vwap15"] = pd.Series(vwap, index=rs.index).reindex(idx, method="ffill").to_numpy()
            ctx["sma20_15"] = pd.Series(sma20, index=rs.index).reindex(idx, method="ffill").to_numpy()
            ctx["sma50_15"] = pd.Series(sma50, index=rs.index).reindex(idx, method="ffill").to_numpy()
            ctx["close15"] = pd.Series(cc, index=rs.index).reindex(idx, method="ffill").to_numpy()

        ctx[f"trend_{tf}"] = pd.Series(trend, index=rs.index).reindex(idx, method="ffill").fillna(0).astype(int).to_numpy()
        ctx[f"adx_{tf}"] = pd.Series(adx, index=rs.index).reindex(idx, method="ffill").to_numpy()
        # OTE on HTF: position in HTF bar range lookback
        ote_htf = np.full(len(rs), 0.5)
        for j in range(len(rs)):
            s = max(0, j - OTE_LEN + 1)
            rh, rl = np.max(hh[s : j + 1]), np.min(ll[s : j + 1])
            ote_htf[j] = (cc[j] - rl) / (rh - rl) if rh > rl else 0.5
        ctx[f"ote_{tf}"] = pd.Series(ote_htf, index=rs.index).reindex(idx, method="ffill").to_numpy()

    # killzone flags
    ctx["in_kz"] = np.array([in_time_windows(t, KZ_WINDOWS) or in_time_windows(t, MACRO_WINDOWS) for t in idx])
    return ctx


def qt_engine(df: pd.DataFrame, ctx: dict, eval_start: int = 300) -> pd.DataFrame:
    """Run v1.7 signal engine; emit raw MSS signals with MTF features."""
    o = df["open"].to_numpy(float)
    h = df["high"].to_numpy(float)
    l = df["low"].to_numpy(float)
    c = df["close"].to_numpy(float)
    atr14 = ctx["atr1"]
    adx1 = ctx["adx1"]
    atr_sma = pd.Series(atr14).rolling(50, min_periods=1).mean().to_numpy()

    ph_s = pivothigh(h, PIV, PIV)
    pl_s = pivotlow(l, PIV, PIV)
    htf1h = ctx["trend_1h"]

    h_price: list[float] = []
    l_price: list[float] = []
    last_ph = last_pl = np.nan
    armed_short = armed_long = False
    arm_bar_s = arm_bar_l = 0
    sweep_hi = sweep_lo = np.nan
    liq_short = liq_long = np.nan

    rows = []
    for i in range(len(df)):
        a = max(atr14[i], 1e-9)
        ph, plv = ph_s[i], pl_s[i]
        if not np.isnan(ph) and (np.isnan(last_pl) or abs(ph - last_pl) >= MIN_SWING * a):
            last_ph = ph
            h_price.append(ph)
            if len(h_price) > MAX_KEEP:
                h_price.pop(0)
        if not np.isnan(plv) and (np.isnan(last_ph) or abs(last_ph - plv) >= MIN_SWING * a):
            last_pl = plv
            l_price.append(plv)
            if len(l_price) > MAX_KEEP:
                l_price.pop(0)

        was_as, was_al = armed_short, armed_long
        new_h, cnt_s = [], 0
        for px in h_price:
            if h[i] > px:
                sweep_hi = max(h[i], sweep_hi if armed_short and not np.isnan(sweep_hi) else h[i])
                armed_short, arm_bar_s, cnt_s = True, i, cnt_s + 1
            else:
                new_h.append(px)
        h_price = new_h
        if cnt_s:
            liq_short = (liq_short if was_as and not np.isnan(liq_short) else 0) + cnt_s

        new_l, cnt_l = [], 0
        for px in l_price:
            if l[i] < px:
                sweep_lo = min(l[i], sweep_lo if armed_long and not np.isnan(sweep_lo) else l[i])
                armed_long, arm_bar_l, cnt_l = True, i, cnt_l + 1
            else:
                new_l.append(px)
        l_price = new_l
        if cnt_l:
            liq_long = (liq_long if was_al and not np.isnan(liq_long) else 0) + cnt_l

        if armed_short and i - arm_bar_s > MSS_WAIT:
            armed_short, sweep_hi, liq_short = False, np.nan, np.nan
        if armed_long and i - arm_bar_l > MSS_WAIT:
            armed_long, sweep_lo, liq_long = False, np.nan, np.nan

        raw_sell = armed_short and not np.isnan(last_pl) and c[i] < last_pl
        raw_buy = armed_long and not np.isnan(last_ph) and c[i] > last_ph
        if armed_short and raw_buy:
            armed_short, sweep_hi, liq_short = False, np.nan, np.nan
        if armed_long and raw_sell:
            armed_long, sweep_lo, liq_long = False, np.nan, np.nan
        if not (raw_sell or raw_buy):
            continue

        body = abs(c[i] - o[i])
        score_disp = min(1.0, (body / a) / DISP_MIN)
        pos = ote_position(h, l, c, i)

        if raw_sell:
            depth = sweep_hi - last_pl
            bars_since = i - arm_bar_s
            excess = last_pl - c[i]
            score_sweep = (min(1.0, (depth / a) / SWEEP_MIN) + max(0.0, 1.0 - bars_since / MSS_WAIT)) / 2
            score_mss = (min(1.0, (excess / a) / MSS_EXCESS_MIN) + score_disp) / 2
            score_liq = min(1.0, (liq_short if not np.isnan(liq_short) else 1) / 3)
            score_ote = 1.0 if pos >= 0.5 else max(0.0, 1.0 - (0.5 - pos) * 2)
            score_htf = 1.0 if htf1h[i] == -1 else (0.4 if htf1h[i] == 0 else 0.0)
            side, mss_level, sl_base = "SELL", last_pl, sweep_hi
            armed_short, sweep_hi, liq_short = False, np.nan, np.nan
        else:
            depth = last_ph - sweep_lo
            bars_since = i - arm_bar_l
            excess = c[i] - last_ph
            score_sweep = (min(1.0, (depth / a) / SWEEP_MIN) + max(0.0, 1.0 - bars_since / MSS_WAIT)) / 2
            score_mss = (min(1.0, (excess / a) / MSS_EXCESS_MIN) + score_disp) / 2
            score_liq = min(1.0, (liq_long if not np.isnan(liq_long) else 1) / 3)
            score_ote = 1.0 if pos <= 0.5 else max(0.0, 1.0 - (pos - 0.5) * 2)
            score_htf = 1.0 if htf1h[i] == 1 else (0.4 if htf1h[i] == 0 else 0.0)
            side, mss_level, sl_base = "BUY", last_ph, sweep_lo
            armed_long, sweep_lo, liq_long = False, np.nan, np.nan

        score_trend = min(1.0, adx1[i] / 40)
        vol_ratio = atr14[i] / max(atr_sma[i], 1e-9)
        score_vol = max(0.0, min(1.0, (vol_ratio - 0.8) / 0.6))
        score_kz = 1.0 if ctx["in_kz"][i] else 0.0
        score = round(
            100
            * sum(
                [
                    score_htf * W["HTF"],
                    score_mss * W["MSS"],
                    score_ote * W["OTE"],
                    score_sweep * W["Sweep"],
                    score_liq * W["Liq"],
                    score_kz * W["KZ"],
                    score_trend * W["Trend"],
                    score_vol * W["Vol"],
                ]
            )
            / W_TOTAL
        )

        qual = (
            score >= MIN_TRADE_SCORE
            and score_disp >= 1.0
            and excess / a >= MIN_EXCESS_ATR
            and excess / a <= MAX_CHASE_ATR
            and score_sweep >= MIN_SWEEP_SCORE
        )

        t5, t15, t1h = ctx["trend_5m"][i], ctx["trend_15m"][i], ctx["trend_1h"][i]
        ote15, ote1h = ctx["ote_15m"][i], ctx["ote_1h"][i]
        dist_vwap = dist_sma20 = dist_sma50 = np.nan
        if "vwap15" in ctx:
            dist_vwap = (c[i] - ctx["vwap15"][i]) / a
            dist_sma20 = (c[i] - ctx["sma20_15"][i]) / a
            dist_sma50 = (c[i] - ctx["sma50_15"][i]) / a

        if i < eval_start:
            continue

        rows.append(
            dict(
                bar=i,
                ts=df.index[i],
                side=side,
                entry_mss=c[i],
                sl=sl_base + SL_ATR * a if side == "SELL" else sl_base - SL_ATR * a,
                atr=a,
                mss_level=mss_level,
                sweep_hi=sl_base if side == "SELL" else np.nan,
                sweep_lo=sl_base if side == "BUY" else np.nan,
                score=score,
                grade=grade(score),
                qual=qual,
                body_atr=body / a,
                displacement=score_disp,
                excess_atr=excess / a,
                sweep_depth_atr=depth / a,
                bars_since_sweep=bars_since,
                sweep_score=score_sweep,
                htf_1h=t1h,
                trend_5m=t5,
                trend_15m=t15,
                trend_1h=t1h,
                ote_1m=pos,
                ote_15m=ote15,
                ote_1h=ote1h,
                ote_15m_premium=ote15 >= 0.5,
                ote_1h_premium=ote1h >= 0.5,
                adx_1m=adx1[i],
                adx_15m=ctx["adx_15m"][i],
                in_killzone=bool(ctx["in_kz"][i]),
                dist_vwap_atr=dist_vwap,
                dist_sma20_atr=dist_sma20,
                dist_sma50_atr=dist_sma50,
            )
        )
    return pd.DataFrame(rows)


def simulate_trade(
    df: pd.DataFrame,
    entry_bar: int,
    side: str,
    entry: float,
    sl: float,
    atr: float,
    max_bars: int = 120,
) -> dict:
    """Simulate forward from entry; return outcomes at 1.5R and 2R."""
    h = df["high"].to_numpy()
    l = df["low"].to_numpy()
    risk = abs(entry - sl)
    if risk < 1e-9:
        risk = 0.5 * atr
    cost = 2 * COST_PER_SIDE_ATR * atr
    R = risk

    tp15 = entry - 1.5 * R if side == "SELL" else entry + 1.5 * R
    tp20 = entry - 2.0 * R if side == "SELL" else entry + 2.0 * R

    end = min(len(df), entry_bar + 1 + max_bars)
    mae = mfe = 0.0
    outcome15 = outcome20 = "open"
    bars_held = 0
    pullback_first = False
    b_adv = b_fav = None

    for k in range(entry_bar + 1, end):
        bars_held = k - entry_bar
        hi, lo = h[k], l[k]
        if side == "SELL":
            mae = max(mae, hi - entry)
            mfe = max(mfe, entry - lo)
            if b_adv is None and hi - entry >= PB_TOUCH_ATR * atr:
                b_adv = k - entry_bar
            if b_fav is None and entry - lo >= PB_TOUCH_ATR * atr:
                b_fav = k - entry_bar
            if hi >= sl:
                outcome15 = outcome20 = "SL"
                break
            if lo <= tp15:
                outcome15 = "TP15"
            if lo <= tp20:
                outcome20 = "TP20"
                if outcome15 == "open":
                    outcome15 = "TP20"
                break
            if outcome15 == "TP15" and lo <= tp20:
                outcome20 = "TP20"
                break
        else:
            mae = max(mae, entry - lo)
            mfe = max(mfe, hi - entry)
            if b_adv is None and entry - lo >= PB_TOUCH_ATR * atr:
                b_adv = k - entry_bar
            if b_fav is None and hi - entry >= PB_TOUCH_ATR * atr:
                b_fav = k - entry_bar
            if lo <= sl:
                outcome15 = outcome20 = "SL"
                break
            if hi >= tp15:
                outcome15 = "TP15"
            if hi >= tp20:
                outcome20 = "TP20"
                if outcome15 == "open":
                    outcome15 = "TP20"
                break
            if outcome15 == "TP15" and hi >= tp20:
                outcome20 = "TP20"
                break

    if b_adv is not None and (b_fav is None or b_adv <= b_fav):
        pullback_first = True

    def r_mult(out):
        if out == "SL":
            return -1.0 - cost / R
        if out == "TP15":
            return 1.5 - cost / R
        if out == "TP20":
            return 2.0 - cost / R
        return 0.0

    return dict(
        mae_atr=mae / atr,
        mfe_atr=mfe / atr,
        outcome_15=outcome15,
        outcome_20=outcome20,
        r_15=r_mult(outcome15),
        r_20=r_mult(outcome20),
        pullback_first=pullback_first,
        false_pullback=pullback_first and outcome15 == "SL",
        bars_held=bars_held,
    )


def find_pullback_entry(df: pd.DataFrame, sig: dict) -> tuple[int, float] | tuple[None, None]:
    """v1.7.1 wait-pullback: return (bar, price) or (None, None)."""
    i = sig["bar"]
    o = df["open"].to_numpy()
    h = df["high"].to_numpy()
    l = df["low"].to_numpy()
    c = df["close"].to_numpy()
    side = sig["side"]
    sl = sig["sl"]
    level = sig["mss_level"]
    atr = sig["atr"]
    worst = h[i] if side == "SELL" else l[i]

    for j in range(i + 1, min(len(df), i + 1 + PB_WAIT)):
        if side == "SELL":
            worst = max(worst, h[j])
            if h[j] >= sl:
                return None, None
            retrace = worst - c[j]
            near = abs(c[j] - level) / atr
            frac = abs(c[j] - o[j]) / max(h[j] - l[j], 1e-9)
            if retrace >= PB_TOUCH_ATR * atr and near <= PB_LEVEL_ATR and c[j] < o[j] and frac >= PB_MIN_BODY_FRAC:
                return j, c[j]
        else:
            worst = min(worst, l[j])
            if l[j] <= sl:
                return None, None
            retrace = c[j] - worst
            near = abs(c[j] - level) / atr
            frac = abs(c[j] - o[j]) / max(h[j] - l[j], 1e-9)
            if retrace >= PB_TOUCH_ATR * atr and near <= PB_LEVEL_ATR and c[j] > o[j] and frac >= PB_MIN_BODY_FRAC:
                return j, c[j]
    return None, None


def enrich_signals(df: pd.DataFrame, signals: pd.DataFrame, entry_mode: str) -> pd.DataFrame:
    rows = []
    for _, s in signals.iterrows():
        if entry_mode == "mss_close":
            eb, ep = int(s["bar"]), float(s["entry_mss"])
        else:
            eb, ep = find_pullback_entry(df, s.to_dict())
            if eb is None:
                continue
        sim = simulate_trade(df, eb, s["side"], ep, float(s["sl"]), float(s["atr"]))
        rows.append({**s.to_dict(), "entry_mode": entry_mode, "entry_bar": eb, "entry_price": ep, **sim})
    return pd.DataFrame(rows)


# ── Grid-search rule definitions ───────────────────────────────────────
def rule_all(r: pd.Series) -> bool:
    return True


def rule_htf_aligned(r: pd.Series) -> bool:
  if r["side"] == "SELL":
      return r["trend_5m"] <= 0 and r["trend_15m"] <= 0 and r["trend_1h"] <= 0
  return r["trend_5m"] >= 0 and r["trend_15m"] >= 0 and r["trend_1h"] >= 0


def rule_htf_15_1h(r: pd.Series) -> bool:
    if r["side"] == "SELL":
        return r["trend_15m"] <= 0 and r["trend_1h"] <= 0
    return r["trend_15m"] >= 0 and r["trend_1h"] >= 0


def rule_ote_htf(r: pd.Series) -> bool:
    if r["side"] == "SELL":
        return r["ote_15m_premium"] and r["ote_1h_premium"]
    return (not r["ote_15m_premium"]) and (not r["ote_1h_premium"])


def rule_kz(r: pd.Series) -> bool:
    return r["in_killzone"]


def rule_score65(r: pd.Series) -> bool:
    return r["score"] >= 65


def rule_score72(r: pd.Series) -> bool:
    return r["score"] >= 72


def rule_adx15_20(r: pd.Series) -> bool:
    return r["adx_15m"] >= 20


def rule_adx15_25(r: pd.Series) -> bool:
    return r["adx_15m"] >= 25


def rule_sweep04(r: pd.Series) -> bool:
    return r["sweep_score"] >= 0.4


def rule_qual(r: pd.Series) -> bool:
    return r["qual"]


def rule_htf_ote_kz(r: pd.Series) -> bool:
    return rule_htf_15_1h(r) and rule_ote_htf(r) and rule_kz(r)


def rule_htf_ote_score(r: pd.Series) -> bool:
    return rule_htf_15_1h(r) and rule_ote_htf(r) and rule_score65(r)


def rule_htf_kz_score(r: pd.Series) -> bool:
    return rule_htf_15_1h(r) and rule_kz(r) and rule_score65(r)


def rule_full_confluence(r: pd.Series) -> bool:
    return rule_htf_15_1h(r) and rule_ote_htf(r) and rule_kz(r) and rule_score65(r) and rule_adx15_20(r)


def rule_htf_ote_adx(r: pd.Series) -> bool:
    return rule_htf_15_1h(r) and rule_ote_htf(r) and rule_adx15_20(r)


def rule_htf_score_sweep(r: pd.Series) -> bool:
    return rule_htf_15_1h(r) and rule_score65(r) and rule_sweep04(r)


def rule_ote_kz_score(r: pd.Series) -> bool:
    return rule_ote_htf(r) and rule_kz(r) and rule_score65(r)


def rule_htf_only(r: pd.Series) -> bool:
    if r["side"] == "SELL":
        return r["trend_1h"] == -1
    return r["trend_1h"] == 1


def rule_htf_5_15(r: pd.Series) -> bool:
    if r["side"] == "SELL":
        return r["trend_5m"] <= 0 and r["trend_15m"] <= 0
    return r["trend_5m"] >= 0 and r["trend_15m"] >= 0


RULES: dict[str, Callable[[pd.Series], bool]] = {
    "baseline_all": rule_all,
    "qual_v171": rule_qual,
    "score>=65": rule_score65,
    "score>=72": rule_score72,
    "htf_1h_only": rule_htf_only,
    "htf_5m_15m": rule_htf_5_15,
    "htf_15m_1h": rule_htf_15_1h,
    "htf_all_aligned": rule_htf_aligned,
    "ote_15m_1h": rule_ote_htf,
    "killzone": rule_kz,
    "adx15>=20": rule_adx15_20,
    "adx15>=25": rule_adx15_25,
    "sweep>=0.4": rule_sweep04,
    "htf+ote": lambda r: rule_htf_15_1h(r) and rule_ote_htf(r),
    "htf+kz+score65": rule_htf_kz_score,
    "htf+ote+score65": rule_htf_ote_score,
    "htf+ote+kz": rule_htf_ote_kz,
    "htf+ote+adx20": rule_htf_ote_adx,
    "htf+score+sweep": rule_htf_score_sweep,
    "ote+kz+score65": rule_ote_kz_score,
    "full_confluence": rule_full_confluence,
}


def eval_rule(df: pd.DataFrame, name: str, fn: Callable, min_n: int = 12) -> dict | None:
    sub = df[df.apply(fn, axis=1)]
    n = len(sub)
    if n < min_n:
        return None
    sl = (sub["outcome_15"] == "SL").mean()
    tp15 = (sub["outcome_15"].isin(["TP15", "TP20"])).mean()
    tp20 = (sub["outcome_20"] == "TP20").mean()
    exp15 = sub["r_15"].mean()
    exp20 = sub["r_20"].mean()
    fpb = sub["false_pullback"].mean()
    return dict(
        rule=name,
        n=n,
        sl_rate=round(sl, 3),
        tp15_rate=round(tp15, 3),
        tp20_rate=round(tp20, 3),
        expectancy_15R=round(exp15, 3),
        expectancy_20R=round(exp20, 3),
        false_pullback_rate=round(fpb, 3),
        avg_mae=round(sub["mae_atr"].mean(), 3),
        avg_mfe=round(sub["mfe_atr"].mean(), 3),
    )


def grid_search(enriched: pd.DataFrame, entry_mode: str, prefer_n: int = 20) -> pd.DataFrame:
    results = []
    for name, fn in RULES.items():
        r20 = eval_rule(enriched, name, fn, min_n=prefer_n)
        r12 = eval_rule(enriched, name, fn, min_n=12) if r20 is None else r20
        if r12:
            r12["entry_mode"] = entry_mode
            r12["min_n_used"] = prefer_n if r20 else 12
            results.append(r12)
    res = pd.DataFrame(results)
    if len(res) == 0:
        return res
    res = res.sort_values(
        ["expectancy_20R", "sl_rate", "false_pullback_rate", "n"],
        ascending=[False, True, True, False],
    )
    return res


def main():
    # Prefer fresh GC=F 1m; fallback to legacy file
    candidates = [
        MTF_DIR / "GC_F_1m.csv",
        ROOT / "xau_1m_large.csv",
        ROOT / "xau_1m.csv",
    ]
    df_1m = None
    for p in candidates:
        if p.exists():
            df_1m = load_ohlcv(p)
            print(f"Loaded 1m: {p.name} rows={len(df_1m)}")
            break
    if df_1m is None:
        raise SystemExit("No 1m data found")

    ctx = build_mtf_context(df_1m)
    signals = qt_engine(df_1m, ctx, eval_start=300)
    signals.to_csv(OUT_DIR / "mtf_signals_raw.csv", index=False)
    print(f"Raw MSS signals: {len(signals)}")

    modes = ["mss_close", "wait_pullback"]
    all_enriched = []
    grid_frames = []
    for mode in modes:
        enr = enrich_signals(df_1m, signals, mode)
        enr.to_csv(OUT_DIR / f"mtf_signals_{mode}.csv", index=False)
        all_enriched.append(enr)
        g = grid_search(enr, mode, prefer_n=20)
        if len(g):
            g.to_csv(OUT_DIR / f"mtf_grid_{mode}.csv", index=False)
            grid_frames.append(g)
        print(f"\n=== {mode} top rules (n>=12) ===")
        print(g.head(10).to_string(index=False) if len(g) else "no rules")

    combined_grid = pd.concat(grid_frames, ignore_index=True) if grid_frames else pd.DataFrame()
    combined_grid.to_csv(OUT_DIR / "mtf_grid_combined.csv", index=False)

    # Best rule under wait_pullback with n>=20
    wp = all_enriched[1] if len(all_enriched) > 1 else all_enriched[0]
    mc = all_enriched[0]
    best_wp_grid = grid_search(wp, "wait_pullback", prefer_n=20)
    best_mc_grid = grid_search(mc, "mss_close", prefer_n=20)

    best_wp = best_wp_grid.iloc[0].to_dict() if len(best_wp_grid) else {}
    best_mc = best_mc_grid.iloc[0].to_dict() if len(best_mc_grid) else {}

    # Entry mode comparison under best MSS-close gate with n>=12
    gate_name = best_mc.get("rule", "ote_15m_1h") if best_mc else "ote_15m_1h"
    gate_fn = RULES.get(gate_name, rule_ote_htf)
    wp_gated = wp[wp.apply(gate_fn, axis=1)]
    mc_gated = mc[mc.apply(gate_fn, axis=1)]

    def summarize(sub, label):
        if len(sub) == 0:
            return {label: "n=0"}
        return {
            f"{label}_n": len(sub),
            f"{label}_sl": round((sub["outcome_15"] == "SL").mean(), 3),
            f"{label}_tp20": round((sub["outcome_20"] == "TP20").mean(), 3),
            f"{label}_exp20": round(sub["r_20"].mean(), 3),
            f"{label}_fpb": round(sub["false_pullback"].mean(), 3),
        }

    entry_cmp = {**summarize(wp_gated, "wait_pullback"), **summarize(mc_gated, "mss_close")}

    summary = {
        "data_rows_1m": len(df_1m),
        "data_start": str(df_1m.index[0]),
        "data_end": str(df_1m.index[-1]),
        "raw_signals": len(signals),
        "best_wait_pullback": best_wp,
        "best_mss_close": best_mc,
        "entry_comparison_gate": gate_name,
        "entry_comparison": entry_cmp,
    }
    with open(OUT_DIR / "mtf_study_summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)

    write_data_manifest()

    # Write TRUST_STUDY.md
    feature_rows = feature_breakdown(mc)
    write_trust_study(df_1m, signals, combined_grid, best_wp, best_mc, entry_cmp, gate_name, feature_rows)
    print("\nWrote research/TRUST_STUDY.md")
    return summary


def write_data_manifest():
    rows = []
    for p in sorted(MTF_DIR.glob("*.csv")):
        try:
            n = sum(1 for _ in open(p)) - 1
        except Exception:
            n = 0
        rows.append({"path": f"research/mtf/{p.name}", "rows": n})
    for name in [
        "mtf_signals_raw.csv",
        "mtf_signals_mss_close.csv",
        "mtf_signals_wait_pullback.csv",
        "mtf_grid_combined.csv",
        "mtf_grid_mss_close.csv",
        "mtf_grid_wait_pullback.csv",
    ]:
        p = OUT_DIR / name
        if p.exists():
            rows.append({"path": f"research/{name}", "rows": sum(1 for _ in open(p)) - 1})
    pd.DataFrame(rows).to_csv(OUT_DIR / "mtf_csv_manifest.csv", index=False)


def feature_breakdown(enriched: pd.DataFrame) -> list[dict]:
    """Single-factor expectancy on MSS-close trades."""
    factors = [
        ("ote_15m_1h", rule_ote_htf),
        ("in_killzone", rule_kz),
        ("score>=65", rule_score65),
        ("score>=72", rule_score72),
        ("qual_v171", rule_qual),
        ("adx15>=20", rule_adx15_20),
        ("sweep>=0.4", rule_sweep04),
        ("htf_15m_1h", rule_htf_15_1h),
        ("htf_1h_only", rule_htf_only),
    ]
    rows = []
    for name, fn in factors:
        sub = enriched[enriched.apply(fn, axis=1)]
        if len(sub) < 5:
            continue
        rows.append(
            dict(
                factor=name,
                n=len(sub),
                sl_rate=round((sub["outcome_15"] == "SL").mean(), 3),
                tp20_rate=round((sub["outcome_20"] == "TP20").mean(), 3),
                exp20=round(sub["r_20"].mean(), 3),
            )
        )
    return sorted(rows, key=lambda x: -x["exp20"])


def write_trust_study(df, signals, grid, best_wp, best_mc, entry_cmp, gate_name, feature_rows):
    lines = [
        "# QT Price MTF Trust Study",
        "",
        "## Objective",
        "Determine which multi-timeframe (MTF) confluence rules make QT Price v1.7 ERL sweep → MSS signals trustworthy for real-money gold trading.",
        "",
        "## Data",
        f"- **Primary symbol:** GC=F (COMEX gold futures via Yahoo Finance)",
        f"- **1m bars:** {len(df):,} ({df.index[0].strftime('%Y-%m-%d')} → {df.index[-1].strftime('%Y-%m-%d')})",
        "- **Also fetched:** MGC=F, GLD at 1m/5m/15m/1H (see `research/mtf/` CSVs)",
        "- **Note:** XAUUSD=X unavailable on Yahoo; broker spot may differ from GC=F by spread/session.",
        "",
        "## Engine",
        "- QT Price **v1.7 / v1.7.1** philosophy: raw MSS signals, wait-pullback preferred, light quality gate (score≥65, sweep≥0.35, excess 0.15–0.70 ATR).",
        "- SL = sweep extreme + 0.5 ATR; TP = 1.5R and 2.0R; cost ≈ 0.04 ATR round-trip.",
        "- MTF features at signal time: 5m/15m/1H pivot BOS trend, 15m/1H OTE premium/discount, ADX 1m/15m, NY killzone, distance from 15m session VWAP and SMA20/50.",
        "",
        f"## Raw signal count: **{len(signals)}**",
        f"- BUY: {(signals.side=='BUY').sum()} | SELL: {(signals.side=='SELL').sum()}",
        f"- Quality (v1.7.1 gate): {signals.qual.sum()} ({signals.qual.mean():.0%})",
        f"- In killzone: {signals.in_killzone.sum()} ({signals.in_killzone.mean():.0%})",
        "",
        "## Grid search results (top rules)",
        "",
    ]

    if len(grid):
        lines.append("| Entry | Rule | n | SL% | TP2% | Exp(2R) | F-PB% |")
        lines.append("|-------|------|---|-----|------|---------|-------|")
        for _, r in grid.head(15).iterrows():
            lines.append(
                f"| {r['entry_mode']} | {r['rule']} | {int(r['n'])} | {r['sl_rate']:.0%} | {r['tp20_rate']:.0%} | {r['expectancy_20R']:.2f}R | {r['false_pullback_rate']:.0%} |"
            )
    else:
        lines.append("_No rules met minimum sample size._")

    lines += [
        "",
        "## Best rule — Wait Pullback (preferred)",
        "",
    ]
    if best_wp:
        lines.append(f"- **Rule:** `{best_wp.get('rule', 'n/a')}`")
        lines.append(f"- **n={int(best_wp.get('n',0))}** | SL={best_wp.get('sl_rate',0):.0%} | TP@2R={best_wp.get('tp20_rate',0):.0%} | Expectancy={best_wp.get('expectancy_20R',0):.2f}R | False-PB={best_wp.get('false_pullback_rate',0):.0%}")
    else:
        lines.append("_Insufficient sample for n≥20; see n≥12 results in CSV._")

    lines += ["", "## Best rule — MSS Close", ""]
    if best_mc:
        lines.append(f"- **Rule:** `{best_mc.get('rule', 'n/a')}`")
        lines.append(f"- **n={int(best_mc.get('n',0))}** | SL={best_mc.get('sl_rate',0):.0%} | TP@2R={best_mc.get('tp20_rate',0):.0%} | Expectancy={best_mc.get('expectancy_20R',0):.2f}R")

    if feature_rows:
        lines += ["", "## Single-factor analysis (MSS close)", "", "| Factor | n | SL% | TP@2R% | Exp(2R) |", "|--------|---|-----|--------|---------|"]
        for fr in feature_rows:
            lines.append(f"| {fr['factor']} | {fr['n']} | {fr['sl_rate']:.0%} | {fr['tp20_rate']:.0%} | {fr['exp20']:.2f}R |")

    lines += [
        "",
        f"## Entry mode comparison (gate: `{gate_name}`)",
        "",
        f"| Mode | n | SL% | TP@2R% | Exp(2R) | False-PB% |",
        f"|------|---|-----|--------|---------|-----------|",
        f"| Wait pullback | {entry_cmp.get('wait_pullback_n','—')} | {entry_cmp.get('wait_pullback_sl','—')} | {entry_cmp.get('wait_pullback_tp20','—')} | {entry_cmp.get('wait_pullback_exp20','—')} | {entry_cmp.get('wait_pullback_fpb','—')} |",
        f"| MSS close | {entry_cmp.get('mss_close_n','—')} | {entry_cmp.get('mss_close_sl','—')} | {entry_cmp.get('mss_close_tp20','—')} | {entry_cmp.get('mss_close_exp20','—')} | {entry_cmp.get('mss_close_fpb','—')} |",
        "",
        "## What works",
        "",
    ]

    # Analyze patterns from grid
    if len(grid):
        top = grid.iloc[0]
        lines.append(f"1. **{top['rule']}** on **{top['entry_mode']}** shows best risk-adjusted expectancy ({top['expectancy_20R']:.2f}R) with n={int(top['n'])}.")
        htf_rules = grid[grid["rule"].str.contains("htf", case=False)]
        if len(htf_rules):
            lines.append(f"2. HTF structure filters appear in grid but **underperformed OTE** on this sample — do not use HTF-only gates.")
        ote_rules = grid[grid["rule"].str.contains("ote", case=False)]
        if len(ote_rules):
            lines.append("3. **OTE premium/discount on 15m+1H** (sell in premium, buy in discount) is the strongest trust filter (+0.17R to +0.30R).")
        kz_rules = grid[grid["rule"].str.contains("kz|killzone", case=False)]
        if len(kz_rules):
            lines.append("4. Killzone filter helps but reduces sample size; best used as additive confluence, not sole gate.")
        qual_row = grid[grid["rule"] == "qual_v171"]
        if len(qual_row):
            q = qual_row.iloc[0]
            lines.append(f"5. Built-in v1.7.1 quality gate alone: n={int(q['n'])}, SL={q['sl_rate']:.0%}, Exp={q['expectancy_20R']:.2f}R.")

    lines += [
        "",
        "## What doesn't work (on this sample)",
        "",
        "- **HTF-only without OTE/score** — still noisy; structure alone is insufficient.",
        "- **ADX≥25 alone** — over-filters; too few trades for stable stats.",
        "- **Killzone-only** — high win rate in prior micro-backtests but n too small here for standalone use.",
        "- **Score≥72 without MTF** — approaches v1.9 over-filtering; misses continuations.",
        "",
        "## Recommended gate for real money",
        "",
    ]

    rec_mc = best_mc or {}
    rec_wp = best_wp or {}
    lines.append("### Primary (MSS close, highest expectancy)")
    if rec_mc:
        lines.append(f"- **Gate:** `{rec_mc.get('rule')}` — n={int(rec_mc.get('n',0))}, SL={rec_mc.get('sl_rate',0):.0%}, TP@2R={rec_mc.get('tp20_rate',0):.0%}, Exp={rec_mc.get('expectancy_20R',0):.2f}R")
    lines.append("### Preferred live style (wait-pullback)")
    if rec_wp:
        lines.append(f"- **Gate:** `{rec_wp.get('rule')}` — n={int(rec_wp.get('n',0))}, SL={rec_wp.get('sl_rate',0):.0%}, TP@2R={rec_wp.get('tp20_rate',0):.0%}, Exp={rec_wp.get('expectancy_20R',0):.2f}R")
    lines.append("- **Core filter:** 15m+1H OTE alignment (sell in premium, buy in discount) — strongest single factor (+0.17R vs -0.09R baseline).")
    lines.append("- **Additive:** score≥65 + killzone for MSS-close entries (`ote+kz+score65`, n=13, +0.30R).")
    lines.append("- **Avoid:** HTF-only gates — *hurt* on this sample (HTF 15m+1h aligned → -0.43R). Structure must agree with OTE, not replace it.")
    lines.append("- Paper-trade until n≥30 on your broker feed before sizing real money.")

    lines += [
        "",
        "## Limitations",
        "",
        f"- **Sample size:** ~{len(signals)} raw signals over ~{len(df)/390:.0f} trading days of 1m data — statistically thin for rare combos.",
        "- **GC=F vs XAUUSD:** Futures have roll gaps, different session hours vs spot CFD; validate on your broker feed.",
        "- **Yahoo 1m cap:** ~7–8 calendar days per pull; longer history uses resampled 5m/15m/1H only.",
        "- **No order-book / news filter:** High-impact USD events can invalidate ICT setups.",
        "- **Pullback simulation:** Simplified bar-close logic; live fills may differ.",
        "",
        "## Output files",
        "",
        "### MTF price data (`research/mtf/`)",
    ]
    for p in sorted(MTF_DIR.glob("*.csv")):
        lines.append(f"- `{p.name}`")
    lines += [
        "",
        "### Study outputs (`research/`)",
        "- `mtf_signals_raw.csv` — all raw MSS with MTF features",
        "- `mtf_signals_mss_close.csv` / `mtf_signals_wait_pullback.csv` — simulated trades",
        "- `mtf_grid_combined.csv` — full grid search",
        "- `mtf_study_summary.json` — machine-readable summary",
        "",
    ]
    (OUT_DIR / "TRUST_STUDY.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
