# DATA_All

Historical futures market data for backtesting. All bar data here is **historical exchange data**,
not backtest, forward-test or live trade results.

## Layout
- `data/raw/databento/<JOB_ID>/`: Databento batch downloads, untouched. **Not committed** (vendor license; manifest contains account URLs).
- `data/processed/<ROOT>/`: QC report and roll schedule (committed); Parquet files (rebuilt locally, not committed).
- `scripts/ingest_databento_ohlcv.py`: raw -> Parquet + QC.

## Rebuild
```
pip install pandas pyarrow zstandard
# unzip the Databento batch into data/raw/databento/<JOB_ID>/ (skip __MACOSX), then:
R=data/raw/databento
python3 scripts/ingest_databento_ohlcv.py $R/GLBX-20261119-NUJUXSDTE3 $R/GLBX-20261021-SUW6SDRRS7 $R/GLBX-20261021-5QBR9J5GST --root MNQ --csv
```

## Datasets
| Root | Source | Schema | Range (ET) | Job |
|---|---|---|---|---|
| MNQ | Databento GLBX.MDP3 | ohlcv-1m (CSV) | 2019-05-05 18:03 to 2023-09-29 16:59 | GLBX-20261119-NUJUXSDTE3 |
| MNQ | Databento GLBX.MDP3 | ohlcv-1m (DBN) | 2022-10-01 to 2025-10-01 (UTC request) | GLBX-20261021-SUW6SDRRS7 |
| MNQ | Databento GLBX.MDP3 | ohlcv-1m (DBN) | 2025-10-01 to 2026-10-20 19:59 ET | GLBX-20261021-5QBR9J5GST |

## Conventions
- Primary timestamp is **`ts_et` (US Eastern, DST-aware)**; `ts_utc` kept for reference. `--csv` writes `<root>_1m_continuous_et.csv.gz` with plain ET timestamps.
- Overlapping bars across downloads are de-duplicated; MNQ overlap (549,866 bars) matched exactly.
- Timestamps: `ts_utc` and `ts_et` (America/New_York) are the bar **open** time. Bars exist only for minutes with trades.
- `session_date`: CME Globex session (18:00 ET previous day to 17:00 ET).
- Continuous series: front = highest-volume contract in the previous session (no lookahead).
  `open/high/low/close` = actual traded prices; `*_adj` = additive back-adjusted.
- `degraded_day`: Databento flagged the UTC date as degraded.
