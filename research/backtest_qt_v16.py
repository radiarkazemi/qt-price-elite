#!/usr/bin/env python3
"""Backtest QT Price v1.6 signal engine on XAU/GC 1m data."""
from __future__ import annotations

import numpy as np
import pandas as pd

LONG = "research/xau_1m_large.csv"  # 7400 GC=F 1m bars
FRESH = "research/xau_1m_large.csv"
FALLBACK = "research/xau_1m.csv"


def pivothigh(arr, left, right):
    out = np.full(len(arr), np.nan)
    for i in range(left, len(arr) - right):
        w = arr[i - left : i + right + 1]
        if arr[i] == np.max(w) and np.sum(w == arr[i]) == 1:
            out[i + right] = arr[i]
    return out


def pivotlow(arr, left, right):
    out = np.full(len(arr), np.nan)
    for i in range(left, len(arr) - right):
        w = arr[i - left : i + right + 1]
        if arr[i] == np.min(w) and np.sum(w == arr[i]) == 1:
            out[i + right] = arr[i]
    return out


def load(path: str) -> pd.DataFrame:
    if path.endswith("250.csv"):
        df = pd.read_csv(path, index_col=0, parse_dates=True)
    else:
        df = pd.read_csv(path)
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.RangeIndex(len(df))
    df.columns = [str(c).lower() for c in df.columns]
    return df[["open", "high", "low", "close"]].astype(float)


def engine(df: pd.DataFrame, eval_start: int = 0) -> pd.DataFrame:
    o = df["open"].to_numpy(float)
    h = df["high"].to_numpy(float)
    l = df["low"].to_numpy(float)
    c = df["close"].to_numpy(float)
    prev = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev), np.abs(l - prev)))
    atr14 = pd.Series(tr).rolling(14, min_periods=1).mean().to_numpy()
    atrSMA = pd.Series(atr14).rolling(50, min_periods=1).mean().to_numpy()

    PIV, MAX_KEEP, MSS_WAIT, MIN_SWING, OTE_LEN = 5, 20, 30, 0.3, 20
    DISP_MIN, SWEEP_MIN, MSS_EXCESS_MIN, HTF_PIV = 0.35, 0.10, 0.15, 5
    ph_s = pivothigh(h, PIV, PIV)
    pl_s = pivotlow(l, PIV, PIV)

    if isinstance(df.index, pd.DatetimeIndex):
        x = pd.DataFrame({"open": o, "high": h, "low": l, "close": c}, index=df.index)
        htf = x.resample("60min").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
        hh, ll, cc = htf["high"].to_numpy(), htf["low"].to_numpy(), htf["close"].to_numpy()
        ph, pl = pivothigh(hh, HTF_PIV, HTF_PIV), pivotlow(ll, HTF_PIV, HTF_PIV)
        lastH = lastL = np.nan
        state = 0
        states = []
        for i in range(len(htf)):
            if not np.isnan(ph[i]):
                lastH = ph[i]
            if not np.isnan(pl[i]):
                lastL = pl[i]
            if not np.isnan(lastH) and i > 0 and cc[i - 1] <= lastH < cc[i]:
                state = 1
            if not np.isnan(lastL) and i > 0 and cc[i - 1] >= lastL > cc[i]:
                state = -1
            states.append(state)
        htfTrend = (
            pd.Series(states, index=htf.index).reindex(df.index, method="ffill").fillna(0).astype(int).to_numpy()
        )
    else:
        n = len(df)
        nb = (n + 59) // 60
        hh = np.array([np.max(h[i * 60 : min(n, (i + 1) * 60)]) for i in range(nb)])
        ll = np.array([np.min(l[i * 60 : min(n, (i + 1) * 60)]) for i in range(nb)])
        cc = np.array([c[min(n, (i + 1) * 60) - 1] for i in range(nb)])
        ph, pl = pivothigh(hh, HTF_PIV, HTF_PIV), pivotlow(ll, HTF_PIV, HTF_PIV)
        lastH = lastL = np.nan
        state = 0
        states = []
        for i in range(nb):
            if not np.isnan(ph[i]):
                lastH = ph[i]
            if not np.isnan(pl[i]):
                lastL = pl[i]
            if not np.isnan(lastH) and i > 0 and cc[i - 1] <= lastH < cc[i]:
                state = 1
            if not np.isnan(lastL) and i > 0 and cc[i - 1] >= lastL > cc[i]:
                state = -1
            states.append(state)
        htfTrend = np.array([states[min(i // 60, nb - 1)] for i in range(n)], int)

    up = np.diff(h, prepend=h[0])
    dn = -np.diff(l, prepend=l[0])
    plus_dm = np.where((up > dn) & (up > 0), up, 0.0)
    minus_dm = np.where((dn > up) & (dn > 0), dn, 0.0)
    atr_r = atr14
    pdi = 100 * pd.Series(plus_dm).rolling(14, min_periods=1).mean().to_numpy() / np.maximum(atr_r, 1e-9)
    mdi = 100 * pd.Series(minus_dm).rolling(14, min_periods=1).mean().to_numpy() / np.maximum(atr_r, 1e-9)
    dx = 100 * np.abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-9)
    adxVal = pd.Series(dx).rolling(14, min_periods=1).mean().to_numpy()

    wHTF, wMSS, wOTE, wSweep, wLiq, wKZ, wTrend, wVol = 20, 20, 20, 15, 10, 8, 5, 2
    wTotal = wHTF + wMSS + wOTE + wSweep + wLiq + wKZ + wTrend + wVol

    def grade(score):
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

    hPrice, lPrice = [], []
    lastPH = lastPL = np.nan
    armedShort = armedLong = False
    armBarS = armBarL = 0
    sweepHiPx = sweepLoPx = liqPoolShort = liqPoolLong = np.nan
    rows = []

    for i in range(len(df)):
        a = max(atr14[i], 1e-9)
        ph, plv = ph_s[i], pl_s[i]
        if not np.isnan(ph) and (np.isnan(lastPL) or abs(ph - lastPL) >= MIN_SWING * a):
            lastPH = ph
            hPrice.append(ph)
            if len(hPrice) > MAX_KEEP:
                hPrice.pop(0)
        if not np.isnan(plv) and (np.isnan(lastPH) or abs(lastPH - plv) >= MIN_SWING * a):
            lastPL = plv
            lPrice.append(plv)
            if len(lPrice) > MAX_KEEP:
                lPrice.pop(0)

        wasAS, wasAL = armedShort, armedLong
        newH, cntS = [], 0
        for px in hPrice:
            if h[i] > px:
                sweepHiPx = max(h[i], sweepHiPx if armedShort and not np.isnan(sweepHiPx) else h[i]) if armedShort else h[i]
                armedShort, armBarS, cntS = True, i, cntS + 1
            else:
                newH.append(px)
        hPrice = newH
        if cntS:
            liqPoolShort = (liqPoolShort if wasAS and not np.isnan(liqPoolShort) else 0) + cntS
        newL, cntL = [], 0
        for px in lPrice:
            if l[i] < px:
                sweepLoPx = min(l[i], sweepLoPx if armedLong and not np.isnan(sweepLoPx) else l[i]) if armedLong else l[i]
                armedLong, armBarL, cntL = True, i, cntL + 1
            else:
                newL.append(px)
        lPrice = newL
        if cntL:
            liqPoolLong = (liqPoolLong if wasAL and not np.isnan(liqPoolLong) else 0) + cntL

        if armedShort and i - armBarS > MSS_WAIT:
            armedShort, sweepHiPx, liqPoolShort = False, np.nan, np.nan
        if armedLong and i - armBarL > MSS_WAIT:
            armedLong, sweepLoPx, liqPoolLong = False, np.nan, np.nan

        rawSell = armedShort and not np.isnan(lastPL) and c[i] < lastPL
        rawBuy = armedLong and not np.isnan(lastPH) and c[i] > lastPH
        if armedShort and rawBuy:
            armedShort, sweepHiPx, liqPoolShort = False, np.nan, np.nan
        if armedLong and rawSell:
            armedLong, sweepLoPx, liqPoolLong = False, np.nan, np.nan
        if not (rawSell or rawBuy):
            continue

        bodySz = abs(c[i] - o[i])
        scoreDisp = min(1.0, (bodySz / a) / DISP_MIN)
        rh = np.max(h[max(0, i - OTE_LEN + 1) : i + 1])
        rl = np.min(l[max(0, i - OTE_LEN + 1) : i + 1])
        pos = (c[i] - rl) / (rh - rl) if rh > rl else 0.5

        if rawSell:
            depth, barsSince, excess = sweepHiPx - lastPL, i - armBarS, lastPL - c[i]
            scoreSweep = (min(1.0, (depth / a) / SWEEP_MIN) + max(0.0, 1.0 - barsSince / MSS_WAIT)) / 2
            scoreMSS = (min(1.0, (excess / a) / MSS_EXCESS_MIN) + scoreDisp) / 2
            scoreLiq = min(1.0, (liqPoolShort if not np.isnan(liqPoolShort) else 1) / 3)
            scoreOTE = 1.0 if pos >= 0.5 else max(0.0, 1.0 - (0.5 - pos) * 2)
            scoreHTF = 1.0 if htfTrend[i] == -1 else (0.4 if htfTrend[i] == 0 else 0.0)
            side, entry, sl = "SELL", c[i], sweepHiPx + 0.5 * a
            risk = sl - entry
            armedShort, sweepHiPx, liqPoolShort = False, np.nan, np.nan
        else:
            depth, barsSince, excess = lastPH - sweepLoPx, i - armBarL, c[i] - lastPH
            scoreSweep = (min(1.0, (depth / a) / SWEEP_MIN) + max(0.0, 1.0 - barsSince / MSS_WAIT)) / 2
            scoreMSS = (min(1.0, (excess / a) / MSS_EXCESS_MIN) + scoreDisp) / 2
            scoreLiq = min(1.0, (liqPoolLong if not np.isnan(liqPoolLong) else 1) / 3)
            scoreOTE = 1.0 if pos <= 0.5 else max(0.0, 1.0 - (pos - 0.5) * 2)
            scoreHTF = 1.0 if htfTrend[i] == 1 else (0.4 if htfTrend[i] == 0 else 0.0)
            side, entry, sl = "BUY", c[i], sweepLoPx - 0.5 * a
            risk = entry - sl
            armedLong, sweepLoPx, liqPoolLong = False, np.nan, np.nan

        scoreTrend = min(1.0, adxVal[i] / 40)
        volRatio = atr14[i] / max(atrSMA[i], 1e-9)
        scoreVol = max(0.0, min(1.0, (volRatio - 0.8) / 0.6))
        score = round(
            100
            * (
                scoreHTF * wHTF
                + scoreMSS * wMSS
                + scoreOTE * wOTE
                + scoreSweep * wSweep
                + scoreLiq * wLiq
                + 0 * wKZ
                + scoreTrend * wTrend
                + scoreVol * wVol
            )
            / wTotal
        )

        end = min(len(df), i + 1 + 30)
        hh, ll = h[i + 1 : end], l[i + 1 : end]
        pullback, mfe, mae, outcome = False, 0.0, 0.0, "open"
        b_adv = b_fav = None
        R = max(risk, 1e-9)
        if len(hh):
            if side == "SELL":
                mae, mfe = float(np.max(hh) - entry), float(entry - np.min(ll))
                for k in range(len(hh)):
                    if b_adv is None and hh[k] - entry >= 0.35 * a:
                        b_adv = k + 1
                    if b_fav is None and entry - ll[k] >= 0.35 * a:
                        b_fav = k + 1
                    if hh[k] >= sl:
                        outcome = "SL"
                        break
                    if entry - ll[k] >= R:
                        outcome = "TP1R"
                        break
                if b_adv is not None and (b_fav is None or b_adv <= b_fav):
                    pullback = True
            else:
                mae, mfe = float(entry - np.min(ll)), float(np.max(hh) - entry)
                for k in range(len(ll)):
                    if b_adv is None and entry - ll[k] >= 0.35 * a:
                        b_adv = k + 1
                    if b_fav is None and hh[k] - entry >= 0.35 * a:
                        b_fav = k + 1
                    if ll[k] <= sl:
                        outcome = "SL"
                        break
                    if hh[k] - entry >= R:
                        outcome = "TP1R"
                        break
                if b_adv is not None and (b_fav is None or b_adv <= b_fav):
                    pullback = True

        if i < eval_start:
            continue
        rows.append(
            dict(
                i=i,
                t=str(df.index[i]),
                side=side,
                score=score,
                grade=grade(score),
                body_atr=bodySz / a,
                mss_excess_atr=excess / a,
                bars_since_sweep=barsSince,
                htf=int(htfTrend[i]),
                pullback_first=pullback,
                mfe_atr=mfe / a,
                mae_atr=mae / a,
                outcome_30=outcome,
                false_pullback=pullback and outcome == "SL",
            )
        )
    return pd.DataFrame(rows)


def show(name, s: pd.DataFrame):
    if len(s) == 0:
        print(f"{name}: n=0")
        return
    print(
        f"{name}: n={len(s):3d} pb={s.pullback_first.mean():.0%} falsePB={s.false_pullback.mean():.0%} "
        f"SL={(s.outcome_30 == 'SL').mean():.0%} TP={(s.outcome_30 == 'TP1R').mean():.0%}"
    )


def main():
    long_df = load(LONG)
    fresh = load(FRESH)
    sig = engine(long_df, eval_start=200)
    print("LONG", len(long_df), "signals", len(sig))
    show("ALL", sig)
    show("score>=65", sig[sig.score >= 65])
    show(
        "QUALITY",
        sig[
            (sig.score >= 65)
            & (sig.body_atr >= 0.35)
            & (sig.mss_excess_atr >= 0.15)
            & (sig.mss_excess_atr <= 0.8)
            & (sig.bars_since_sweep <= 12)
            & (
                ((sig.side == "BUY") & (sig.htf == 1))
                | ((sig.side == "SELL") & (sig.htf == -1))
                | (sig.htf == 0)
            )
        ],
    )
    sig200 = engine(fresh, eval_start=len(fresh) - 200)
    print("\nLAST200", len(sig200))
    if len(sig200):
        print(sig200[["t", "side", "grade", "score", "pullback_first", "outcome_30"]].to_string(index=False))
    sig.to_csv("research/qt_v16_long_signals.csv", index=False)
    sig200.to_csv("research/qt_v16_last200_signals.csv", index=False)


if __name__ == "__main__":
    main()
