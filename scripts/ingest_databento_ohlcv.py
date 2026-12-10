#!/usr/bin/env python3
"""Ingest a Databento GLBX.MDP3 ohlcv-1m batch download (parent symbology,
split by symbol, CSV + zstd) into clean Parquet files.

Usage:
    python3 scripts/ingest_databento_ohlcv.py data/raw/databento/<JOB_A> [<JOB_B> ...] --root MNQ [--csv]

Accepts CSV (.csv.zst) and DBN (.dbn.zst) downloads. Overlapping bars across
jobs are de-duplicated (later job on the command line wins) and reported.

Writes to data/processed/<ROOT>/:
    <root>_1m_outrights.parquet   every outright contract, every bar
    <root>_1m_spreads.parquet     calendar spreads (e.g. MNQH0-MNQM0)
    <root>_1m_continuous.parquet  front-month continuous series (unadjusted + back-adjusted)
    <root>_rolls.csv              roll schedule and back-adjust offsets
    <root>_qc_report.md           data-quality report

Conventions (Databento facts, see their ohlcv schema docs):
  * ts_event is the bar OPEN time, UTC. 09:30 ET bar = 09:30:00-09:30:59.
  * A bar exists only if at least one trade printed in that minute.
    Missing minutes = no trades, not necessarily a data error.

Choices made here (ours, not Databento's):
  * Session date: CME Globex day runs 18:00 ET -> 17:00 ET; a bar belongs to
    the session date of (ts_et + 6h).
  * Roll rule: the front contract for session D is the outright with the highest
    total volume in session D-1 (no lookahead). Rolls only move forward in expiry.
  * Back-adjustment: additive. Offset = close(new) - close(old) at the last
    minute of session D-1 in which both contracts traded. All bars before the roll
    are shifted by the sum of all later offsets. Use *_adj columns for
    multi-month swing/level work, unadjusted columns for anything tied to the
    actual traded price on that day (intraday levels, P&L in points).
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
from datetime import time

import numpy as np
import pandas as pd

ET = "America/New_York"
MONTHS = {"F": 1, "G": 2, "H": 3, "J": 4, "K": 5, "M": 6, "N": 7, "Q": 8, "U": 9, "V": 10, "X": 11, "Z": 12}
TICK = {"MNQ": 0.25, "NQ": 0.25, "MES": 0.25, "ES": 0.25, "M2K": 0.1, "RTY": 0.1, "MYM": 1.0, "YM": 1.0}
RTH_START, RTH_END = time(9, 30), time(16, 0)


def expiry_key(sym: str, root: str, first_bar_year: int) -> tuple[int, int]:
    """Single-digit year codes are ambiguous; the expiry year is the first year
    ending in that digit that is >= the year the contract first traded."""
    m = re.fullmatch(rf"{root}([FGHJKMNQUVXZ])(\d)", sym)
    if not m:
        raise ValueError(f"not an outright: {sym}")
    d = int(m.group(2))
    y = first_bar_year - first_bar_year % 10 + d
    if y < first_bar_year:
        y += 10
    return y, MONTHS[m.group(1)]


def _read_one(path: str) -> pd.DataFrame:
    if path.endswith(".dbn.zst") or path.endswith(".dbn"):
        import databento as db
        d = db.DBNStore.from_file(path).to_df(price_type="float", pretty_ts=True, map_symbols=True)
        return d.reset_index()
    return pd.read_csv(path, compression="zstd" if path.endswith(".zst") else None)


def load(job_dirs: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """Read every job dir, tag rows with job order, and de-duplicate overlapping
    bars (later job wins). Returns the frame and a list of overlap notes."""
    frames = []
    for k, job_dir in enumerate(job_dirs):
        files = sorted(glob.glob(os.path.join(job_dir, "*.ohlcv-1m.*.csv.zst")) +
                       glob.glob(os.path.join(job_dir, "*.ohlcv-1m.*.dbn.zst")))
        if not files:
            raise SystemExit(f"no ohlcv-1m csv.zst/dbn.zst files in {job_dir}")
        d = pd.concat([_read_one(f) for f in files], ignore_index=True)
        d["job"] = k
        frames.append(d)
    df = pd.concat(frames, ignore_index=True)
    df["ts_utc"] = pd.to_datetime(df["ts_event"], utc=True)
    df = df.drop(columns=["ts_event", "rtype", "publisher_id"])
    for c in ("open", "high", "low", "close"):
        df[c] = df[c].astype("float64")
    df["volume"] = df["volume"].astype("int64")
    df["instrument_id"] = df["instrument_id"].astype("int64")

    notes = []
    key = ["symbol", "ts_utc"]
    dup = df[df.duplicated(key, keep=False)]
    if len(dup):
        cols = ["open", "high", "low", "close", "volume"]
        g = dup.groupby(key)[cols].nunique()
        mismatch = (g > 1).any(axis=1)
        notes.append(f"{len(g):,} bars appear in more than one download; "
                     f"{int(mismatch.sum()):,} of them differ in OHLCV (newer download kept).")
        if mismatch.any():
            ex = g[mismatch].head(5).index.tolist()
            notes.append("Examples of differing bars: " + ", ".join(f"{s} {t}" for s, t in ex))
    df = df.sort_values("job").drop_duplicates(key, keep="last").drop(columns="job")

    df["ts_et"] = df["ts_utc"].dt.tz_convert(ET)
    df["session_date"] = (df["ts_et"] + pd.Timedelta(hours=6)).dt.date
    front_cols = ["ts_et", "session_date", "symbol", "open", "high", "low", "close", "volume"]
    df = df[front_cols + [c for c in df.columns if c not in front_cols]]
    return df.reset_index(drop=True), notes


def build_continuous(out: pd.DataFrame, order: dict[str, tuple]) -> tuple[pd.DataFrame, pd.DataFrame]:
    vol = out.groupby(["session_date", "symbol"])["volume"].sum().unstack(fill_value=0)
    sessions = list(vol.index)
    front = {}
    cur = None
    for i, d in enumerate(sessions):
        ref = vol.iloc[i - 1] if i > 0 else vol.iloc[0]
        cand = ref.idxmax()
        if cur is None or order[cand] > order[cur]:
            cur = cand
        front[d] = cur

    out_idx = out.set_index(["symbol", "ts_utc"]).sort_index()
    rolls = []
    for i in range(1, len(sessions)):
        d_prev, d = sessions[i - 1], sessions[i]
        old, new = front[d_prev], front[d]
        if old == new:
            continue
        prev = out[out["session_date"] == d_prev]
        a = prev[prev.symbol == old].set_index("ts_utc")["close"]
        b = prev[prev.symbol == new].set_index("ts_utc")["close"]
        common = a.index.intersection(b.index)
        if len(common) == 0:
            raise RuntimeError(f"no common minute for roll {old}->{new} on {d_prev}")
        t = common.max()
        rolls.append({
            "effective_session": d, "from": old, "to": new,
            "ref_ts_utc": t, "old_close": a[t], "new_close": b[t],
            "offset": b[t] - a[t],
            "old_vol_prev_session": int(vol.loc[d_prev, old]),
            "new_vol_prev_session": int(vol.loc[d_prev, new]),
        })
    rolls = pd.DataFrame(rolls)

    sel = pd.Series(front, name="front").rename_axis("session_date").reset_index()
    cont = out.merge(sel, on="session_date")
    cont = cont[cont.symbol == cont.front].drop(columns="front").sort_values("ts_utc").reset_index(drop=True)

    # cumulative offset applied to bars BEFORE each roll
    cont["adj_offset"] = 0.0
    for r in rolls.itertuples():
        cont.loc[cont.session_date < r.effective_session, "adj_offset"] += r.offset
    for c in ("open", "high", "low", "close"):
        cont[f"{c}_adj"] = cont[c] + cont["adj_offset"]
    return cont, rolls


def qc(out, spreads, cont, rolls, conditions, root, job_id, notes=()) -> str:
    L = [f"# {root} 1-minute data QC report", "", f"Source: Databento GLBX.MDP3 ohlcv-1m, batch job(s) `{job_id}`.",
         "Data type: **historical exchange bar data** (input for backtests, not trade results).", ""]
    L += ["## Coverage", "",
          f"- Outright contracts: {out.symbol.nunique()} ({', '.join(sorted(out.symbol.unique(), key=lambda s: ORDER[s]))})",
          f"- Calendar spreads: {spreads.symbol.nunique()} (kept separately, not used in continuous series)",
          f"- Outright bars: {len(out):,}; continuous bars: {len(cont):,}",
          f"- First bar (ET): {out.ts_et.min()}; last bar (ET): {out.ts_et.max()}",
          f"- Sessions in continuous series: {cont.session_date.nunique():,}", ""]

    if notes:
        L += ["## Overlapping downloads", ""] + [f"- {n}" for n in notes] + [""]
    tick = TICK.get(root)
    bad_hl = out[(out.high < out[["open", "close"]].max(axis=1)) | (out.low > out[["open", "close"]].min(axis=1))]
    dups = out.duplicated(["symbol", "ts_utc"]).sum()
    nonpos = (out.volume <= 0).sum()
    offtick = 0
    if tick:
        px = out[["open", "high", "low", "close"]].to_numpy()
        offtick = int((np.abs(px / tick - np.round(px / tick)) > 1e-6).any(axis=1).sum())
    L += ["## Integrity checks (all outright bars)", "",
          f"- OHLC inconsistent (high < max(O,C) or low > min(O,C)): {len(bad_hl)}",
          f"- Duplicate (symbol, timestamp): {dups}",
          f"- Volume <= 0: {nonpos}",
          f"- Prices off the {tick} tick grid: {offtick}", ""]

    # RTH completeness on the continuous series
    t = cont.ts_et.dt.time
    rth = cont[(t >= RTH_START) & (t < RTH_END)]
    per = rth.groupby("session_date").size()
    wk = pd.Series(pd.to_datetime(per.index).year, index=per.index)
    full = per[per >= 390]
    L += ["## RTH completeness (continuous series, 09:30-15:59 ET bar opens, 390 max)", "",
          "Missing minutes mean no trade printed in that minute. In early MNQ (2019) that is mostly thin liquidity, not data loss.", "",
          "| Year | Sessions with RTH | Full 390 | Median bars | Min bars |", "|---|---|---|---|---|"]
    for y, g in per.groupby(wk):
        L.append(f"| {y} | {len(g)} | {(g >= 390).sum()} | {int(g.median())} | {int(g.min())} |")
    short = per[per < 300]
    L += ["", f"Sessions with < 300 RTH bars (early closes / holidays / thin days): {len(short)}", ""]
    if len(short):
        L.append(", ".join(f"{d} ({n})" for d, n in short.items()))
        L.append("")

    deg = [c["date"] for c in conditions if c["condition"] != "available"]
    cont_utc_dates = set(cont.ts_utc.dt.strftime("%Y-%m-%d"))
    deg_in = [d for d in deg if d in cont_utc_dates]
    L += ["## Databento 'degraded' dates (UTC)", "",
          f"Databento flags {len(deg)} dates in the request window as degraded; {len(deg_in)} fall inside the {root} continuous series:",
          ", ".join(deg_in) if deg_in else "none", "",
          "These are flagged in the `degraded_day` column. Consider excluding them from backtests or checking them by hand.", ""]

    # largest 1m moves in the continuous series, excluding roll boundaries
    c = cont.copy()
    c["ret"] = c.close.pct_change()  # unadjusted: % moves on back-adjusted prices are distorted
    c["same_contract"] = c.symbol.eq(c.symbol.shift())
    big = c[c.same_contract].reindex(c[c.same_contract].ret.abs().sort_values(ascending=False).index).head(10)
    L += ["## Largest close-to-close 1m moves (same contract)", "",
          "Check these against known events before trusting them; they could be real (news) or bad prints.", "",
          "| ts (ET) | symbol | prev close -> close | move |", "|---|---|---|---|"]
    for r in big.itertuples():
        prev = r.close / (1 + r.ret)
        L.append(f"| {r.ts_et} | {r.symbol} | {prev:.2f} -> {r.close:.2f} | {r.ret*100:+.2f}% |")

    L += ["", "## Roll schedule", "", f"{len(rolls)} rolls. Rule: front = highest volume in the previous session.", "",
          "| Effective session | From | To | Offset (pts) |", "|---|---|---|---|"]
    for r in rolls.itertuples():
        L.append(f"| {r.effective_session} | {r._2} | {r.to} | {r.offset:+.2f} |")
    return "\n".join(L) + "\n"


ORDER: dict = {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job_dirs", nargs="+", help="one or more Databento job dirs, oldest first")
    ap.add_argument("--root", required=True, help="product root, e.g. MNQ, ES")
    ap.add_argument("--out", default="data/processed")
    ap.add_argument("--csv", action="store_true", help="also write the continuous series as CSV (ET timestamps)")
    a = ap.parse_args()
    root = a.root.upper()
    job_ids = [os.path.basename(os.path.normpath(j)) for j in a.job_dirs]

    df, notes = load(a.job_dirs)
    is_spread = df.symbol.str.contains("-")
    spreads, out = df[is_spread].copy(), df[~is_spread].copy()
    first_year = out.groupby("symbol").ts_utc.min().dt.year
    ORDER.update({s: expiry_key(s, root, int(first_year[s])) for s in out.symbol.unique()})
    out["expiry_ym"] = out.symbol.map(lambda s: "%d-%02d" % ORDER[s])

    cont, rolls = build_continuous(out, ORDER)
    conditions = []
    for j in a.job_dirs:
        p = os.path.join(j, "condition.json")
        if os.path.exists(p):
            conditions += json.load(open(p))
    deg = {c["date"] for c in conditions if c["condition"] != "available"}
    cont["degraded_day"] = cont.ts_utc.dt.strftime("%Y-%m-%d").isin(deg)

    od = os.path.join(a.out, root)
    os.makedirs(od, exist_ok=True)
    lo = root.lower()
    out.sort_values(["symbol", "ts_utc"]).to_parquet(f"{od}/{lo}_1m_outrights.parquet", index=False, compression="zstd")
    spreads.sort_values(["symbol", "ts_utc"]).to_parquet(f"{od}/{lo}_1m_spreads.parquet", index=False, compression="zstd")
    cont.to_parquet(f"{od}/{lo}_1m_continuous.parquet", index=False, compression="zstd")
    if a.csv:
        c = cont.drop(columns=["ts_utc", "instrument_id"]).copy()
        c["ts_et"] = c.ts_et.dt.strftime("%Y-%m-%d %H:%M:%S")
        c.to_csv(f"{od}/{lo}_1m_continuous_et.csv.gz", index=False, compression="gzip")
    rolls.to_csv(f"{od}/{lo}_rolls.csv", index=False)
    with open(f"{od}/{lo}_qc_report.md", "w") as f:
        f.write(qc(out, spreads, cont, rolls, conditions, root, ", ".join(job_ids), notes))
    print(f"wrote {od}: {len(out):,} outright bars, {len(cont):,} continuous bars, {len(rolls)} rolls")
    for n in notes:
        print(" ", n)


if __name__ == "__main__":
    main()
