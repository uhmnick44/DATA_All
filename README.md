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
python3 scripts/ingest_databento_ohlcv.py data/raw/databento/GLBX-20261119-NUJUXSDTE3 --root MNQ
```

## Datasets
| Root | Source | Schema | Range (ET) | Job |
|---|---|---|---|---|
| MNQ | Databento GLBX.MDP3 | ohlcv-1m | 2019-05-05 18:03 to 2023-09-29 16:59 | GLBX-20261119-NUJUXSDTE3 |

## Conventions
- Timestamps: `ts_utc` and `ts_et` (America/New_York) are the bar **open** time. Bars exist only for minutes with trades.
- `session_date`: CME Globex session (18:00 ET previous day to 17:00 ET).
- Continuous series: front = highest-volume contract in the previous session (no lookahead).
  `open/high/low/close` = actual traded prices; `*_adj` = additive back-adjusted.
- `degraded_day`: Databento flagged the UTC date as degraded.
