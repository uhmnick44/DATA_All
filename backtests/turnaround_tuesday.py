#!/usr/bin/env python3
"""Turnaround Tuesday backtest on MNQ 1-minute data (Databento, ET timestamps).

Rules (v1, locked before results were seen):
  Close(D)  = close of the last bar whose ET open time is < 16:55 on session D
              (i.e. the price at 16:55:00). Session must also have bars after
              16:00 (excludes early-close / holiday sessions).
  LONG  if  Close(Mon) < Close(Fri) < Close(Thu)
  SHORT if  Close(Mon) > Close(Fri) > Close(Thu)
  Thu/Fri/Mon must be the calendar dates Mon-4, Mon-3, Mon (no holiday gaps).
  All prices from ONE contract: the front contract of the trade session.

  Variant A: entry = open of the first bar of the Tuesday session (Mon 18:00 ET),
             exit = close of last bar before 17:00 ET Tuesday.
  Variant B: entry = open of the first bar of the Wednesday session (Tue 18:00 ET),
             exit = close of last bar before 17:00 ET Wednesday.
  No stop, no target. Time exit only.

  Baseline: same entry/exit every eligible week, no condition, long only.

Costs (assumptions, replace with your broker's numbers):
  slippage 1 tick (0.25 pt) per side, commission+fees $1.50 per round turn.
  MNQ multiplier: $2 per index point (CME contract spec).

Data type: BACKTEST on historical bars. Not forward-test, not live.
"""
from __future__ import annotations

import sys
from datetime import time, timedelta

import numpy as np
import pandas as pd

DATA = "data/processed/MNQ"
PV = 2.0                 # $ per point, MNQ
SLIP_PTS = 0.25          # per side
COMM_RT = 1.50           # $ per round turn (assumption)
OOS_START = pd.Timestamp("2025-01-01").date()


def session_table(out: pd.DataFrame) -> pd.DataFrame:
    """Per (symbol, session_date): first bar open, 16:55 close, last close, full-session flag."""
    t = out.ts_et.dt.time
    g = out.groupby(["symbol", "session_date"])
    first = g.first()[["ts_et", "open"]].rename(columns={"ts_et": "first_ts", "open": "sess_open"})
    pre = out[(t < time(16, 55)) & (t >= time(9, 30))]
    c1655 = pre.groupby(["symbol", "session_date"]).last()[["ts_et", "close"]].rename(
        columns={"ts_et": "c1655_ts", "close": "c1655"})
    rth_end = out[(t >= time(16, 0)) & (t < time(17, 0))]
    last = rth_end.groupby(["symbol", "session_date"]).last()[["ts_et", "close"]].rename(
        columns={"ts_et": "last_ts", "close": "sess_close"})
    s = first.join(c1655, how="left").join(last, how="left")
    s["full"] = s.last_ts.notna() & s.c1655.notna()
    return s


def path_stats(out_idx, sym, t0, t1, entry, side):
    bars = out_idx.loc[sym]
    bars = bars[(bars.index >= t0) & (bars.index <= t1)]
    hi, lo = bars.high.max(), bars.low.min()
    mfe = (hi - entry) if side > 0 else (entry - lo)
    mae = (entry - lo) if side > 0 else (hi - entry)
    return mae, mfe


def run(out, cont, sess, variant):
    front = cont.groupby("session_date").symbol.first()
    out_idx = out.set_index(["symbol", "ts_et"]).sort_index()
    trades = []
    for mon in sorted(d for d in front.index if d.weekday() == 0):
        thu, fri = mon - timedelta(days=4), mon - timedelta(days=3)
        trade_day = mon + timedelta(days=1 if variant == "A" else 2)
        if trade_day not in front.index:
            continue
        sym = front[trade_day]
        keys = [(sym, d) for d in (thu, fri, mon, trade_day)]
        if not all(k in sess.index for k in keys):
            continue
        rows = [sess.loc[k] for k in keys]
        if not all(r.full for r in rows):
            continue
        if variant == "B" and (sym, mon + timedelta(days=1)) not in sess.index:
            continue
        cthu, cfri, cmon = rows[0].c1655, rows[1].c1655, rows[2].c1655
        td = rows[3]
        if td.first_ts.time() < time(18, 0) or td.first_ts.time() > time(18, 15):
            continue  # first bar must be at the session open
        cond = 1 if (cmon < cfri < cthu) else (-1 if (cmon > cfri > cthu) else 0)
        entry, exit_ = td.sess_open, td.sess_close
        for side, label in ((1, "baseline_long"), (cond, "signal")):
            if side == 0:
                continue
            pts = (exit_ - entry) * side
            net_pts = pts - 2 * SLIP_PTS
            mae, mfe = path_stats(out_idx, sym, td.first_ts, td.last_ts, entry, side)
            trades.append({
                "set": label if label == "baseline_long" else ("long" if side > 0 else "short"),
                "variant": variant, "monday": mon, "trade_session": trade_day, "symbol": sym,
                "thu": cthu, "fri": cfri, "mon": cmon, "entry_ts": td.first_ts, "entry": entry,
                "exit_ts": td.last_ts, "exit": exit_, "side": side, "gross_pts": pts,
                "net_pts": net_pts, "net_usd": net_pts * PV - COMM_RT, "mae_pts": mae, "mfe_pts": mfe,
                "sample": "OOS" if trade_day >= OOS_START else "IS",
            })
    return pd.DataFrame(trades)


def stats(t: pd.DataFrame) -> dict:
    if t.empty:
        return {"n": 0}
    r = t.net_usd.to_numpy()
    w, l = r[r > 0], r[r <= 0]
    eq = np.cumsum(r)
    dd = (eq - np.maximum.accumulate(np.concatenate([[0], eq]))[1:]).min()
    streak = cur = 0
    for x in r:
        cur = cur + 1 if x <= 0 else 0
        streak = max(streak, cur)
    se = r.std(ddof=1) / np.sqrt(len(r)) if len(r) > 1 else np.nan
    return {
        "n": len(r), "win%": 100 * len(w) / len(r),
        "avg_win$": w.mean() if len(w) else 0, "avg_loss$": l.mean() if len(l) else 0,
        "exp$/trade": r.mean(), "t_stat": r.mean() / se if se and se > 0 else np.nan,
        "PF": w.sum() / -l.sum() if l.sum() < 0 else np.inf, "total$": r.sum(),
        "maxDD$": dd, "max_loss_streak": streak,
        "med_MAE_pts": t.mae_pts.median(), "p90_MAE_pts": t.mae_pts.quantile(0.9),
        "med_MFE_pts": t.mfe_pts.median(),
    }


def main():
    out = pd.read_parquet(f"{DATA}/mnq_1m_outrights.parquet",
                          columns=["ts_et", "session_date", "symbol", "open", "high", "low", "close"])
    cont = pd.read_parquet(f"{DATA}/mnq_1m_continuous.parquet", columns=["session_date", "symbol"])
    sess = session_table(out)
    all_t = pd.concat([run(out, cont, sess, v) for v in ("A", "B")], ignore_index=True)
    all_t.to_csv("backtests/results/turnaround_tuesday_trades.csv", index=False)

    rows = []
    for (v, s), g in all_t.groupby(["variant", "set"]):
        for samp, gg in [("ALL", g), ("IS 2019-24", g[g["sample"] == "IS"]), ("OOS 2025-26", g[g["sample"] == "OOS"])]:
            rows.append({"variant": v, "set": s, "sample": samp, **stats(gg)})
    res = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(res.round(2).to_string(index=False))
    res.round(3).to_csv("backtests/results/turnaround_tuesday_summary.csv", index=False)

    # by year, variant A signals vs baseline
    a = all_t[all_t.variant == "A"].copy()
    a["year"] = pd.to_datetime(a.trade_session).dt.year
    print("\nVariant A by year (net $ per trade, n):")
    print(a.groupby(["year", "set"]).net_usd.agg(["count", "mean", "sum"]).round(1).unstack("set").to_string())


if __name__ == "__main__":
    sys.exit(main())
