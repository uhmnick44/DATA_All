#!/usr/bin/env python3
"""Turnaround Tuesday v2 on MNQ 1-minute data. Separate variant; v1 is unchanged.

Rules (locked before results were seen):
  Condition (same as v1): Close = price at 16:55 ET (close of last bar < 16:55).
    LONG  if Close(Mon) < Close(Fri) < Close(Thu)
    SHORT if Close(Mon) > Close(Fri) > Close(Thu)
    Thu/Fri/Mon = Mon-4, Mon-3, Mon; all sessions full (bars after 16:00);
    all prices from the front contract of the Tuesday session.
  Entry: open of the Tuesday 09:30 ET bar (+1 tick slippage).
  Target: Monday high (long) / Monday low (short).
     v2-full: Monday full Globex session (Sun 18:00 - Mon 17:00 ET)
     v2-rth : Monday 09:30-15:59 ET bars
     Filled only if price trades 1 tick THROUGH the level. Fill at the level.
     If entry is already at/through the target, no trade.
  No stop. Otherwise exit at the close of the Tuesday 16:59 bar (-1 tick slippage).
  Baseline: same mechanics every eligible Tuesday, long, no condition.

Costs (assumptions): 1 tick slippage on market fills, $1.50 commission per round turn.
MNQ $2/point (CME spec). BACKTEST results on historical bars.
"""
from __future__ import annotations

from datetime import time, timedelta

import numpy as np
import pandas as pd

from turnaround_tuesday import COMM_RT, OOS_START, PV, SLIP_PTS, session_table, stats

DATA = "data/processed/MNQ"
TICK = 0.25


def main():
    out = pd.read_parquet(f"{DATA}/mnq_1m_outrights.parquet",
                          columns=["ts_et", "session_date", "symbol", "open", "high", "low", "close"])
    cont = pd.read_parquet(f"{DATA}/mnq_1m_continuous.parquet", columns=["session_date", "symbol"])
    sess = session_table(out)
    front = cont.groupby("session_date").symbol.first()
    by = {k: g.set_index("ts_et").sort_index() for k, g in out.groupby(["symbol", "session_date"])}

    trades = []
    for mon in sorted(d for d in front.index if d.weekday() == 0):
        thu, fri, tue = mon - timedelta(days=4), mon - timedelta(days=3), mon + timedelta(days=1)
        if tue not in front.index:
            continue
        sym = front[tue]
        keys = [(sym, d) for d in (thu, fri, mon, tue)]
        if not all(k in sess.index and sess.loc[k].full for k in keys):
            continue
        cthu, cfri, cmon = (sess.loc[k].c1655 for k in keys[:3])
        cond = 1 if (cmon < cfri < cthu) else (-1 if (cmon > cfri > cthu) else 0)

        mb, tb = by[(sym, mon)], by[(sym, tue)]
        mt = mb.index.time
        mon_rth = mb[(mt >= time(9, 30)) & (mt < time(16, 0))]
        tt = tb.index.time
        day = tb[(tt >= time(9, 30)) & (tt < time(17, 0))]
        if day.empty or day.index[0].time() != time(9, 30):
            continue  # need an actual 09:30 bar
        entry_open = day.open.iloc[0]

        for side, label in ((1, "baseline_long"), (cond, "signal")):
            if side == 0:
                continue
            name = label if label == "baseline_long" else ("long" if side > 0 else "short")
            for tgt_kind, ref in (("full", mb), ("rth", mon_rth)):
                tgt = ref.high.max() if side > 0 else ref.low.min()
                if (entry_open - tgt) * side >= 0:
                    trades.append({"set": name, "target": tgt_kind, "monday": mon, "status": "skipped_past_target"})
                    continue
                entry = entry_open + side * SLIP_PTS
                hit = (day.high >= tgt + TICK) if side > 0 else (day.low <= tgt - TICK)
                if hit.any():
                    t_exit = hit.idxmax()
                    exit_px, how = tgt, "target"
                    path = day.loc[:t_exit]
                else:
                    t_exit = day.index[-1]
                    exit_px, how = day.close.iloc[-1] - side * SLIP_PTS, "time"
                    path = day
                mae = (entry - path.low.min()) if side > 0 else (path.high.max() - entry)
                mfe = (path.high.max() - entry) if side > 0 else (entry - path.low.min())
                pts = (exit_px - entry) * side
                trades.append({
                    "set": name, "target": tgt_kind, "monday": mon, "status": how, "symbol": sym,
                    "entry_ts": day.index[0], "entry": entry, "target_px": tgt,
                    "target_dist": abs(tgt - entry), "exit_ts": t_exit, "exit": exit_px,
                    "side": side, "net_pts": pts, "net_usd": pts * PV - COMM_RT,
                    "mae_pts": max(mae, 0), "mfe_pts": max(mfe, 0),
                    "sample": "OOS" if tue >= OOS_START else "IS",
                })

    t = pd.DataFrame(trades)
    t.to_csv("backtests/results/turnaround_tuesday_v2_trades.csv", index=False)
    taken = t[t.status != "skipped_past_target"]

    rows = []
    for (tk, s), g in taken.groupby(["target", "set"]):
        skipped = ((t.target == tk) & (t.set == s) & (t.status == "skipped_past_target")).sum()
        for samp, gg in [("ALL", g), ("IS 2019-24", g[g["sample"] == "IS"]), ("OOS 2025-26", g[g["sample"] == "OOS"])]:
            rows.append({"target": tk, "set": s, "sample": samp, "skipped": skipped if samp == "ALL" else "",
                         "tp_hit%": 100 * (gg.status == "target").mean() if len(gg) else np.nan,
                         "med_tgt_dist": gg.target_dist.median(), **stats(gg)})
    res = pd.DataFrame(rows)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 30)
    print(res.round(2).to_string(index=False))
    res.round(3).to_csv("backtests/results/turnaround_tuesday_v2_summary.csv", index=False)

    print("\nby exit type (full target):")
    f = taken[taken.target == "full"]
    print(f.groupby(["set", "status"]).net_usd.agg(["count", "mean"]).round(1).to_string())


if __name__ == "__main__":
    main()
