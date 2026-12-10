# MNQ 1-minute data QC report

Source: Databento GLBX.MDP3 ohlcv-1m, batch job(s) `GLBX-20261119-NUJUXSDTE3, GLBX-20261021-SUW6SDRRS7, GLBX-20261021-5QBR9J5GST`.
Data type: **historical exchange bar data** (input for backtests, not trade results).

## Coverage

- Outright contracts: 34 (MNQM9, MNQU9, MNQZ9, MNQH0, MNQM0, MNQU0, MNQZ0, MNQH1, MNQM1, MNQU1, MNQZ1, MNQH2, MNQM2, MNQU2, MNQZ2, MNQH3, MNQM3, MNQU3, MNQZ3, MNQH4, MNQM4, MNQU4, MNQZ4, MNQH5, MNQM5, MNQU5, MNQZ5, MNQH6, MNQM6, MNQU6, MNQZ6, MNQH7, MNQM7, MNQU7)
- Calendar spreads: 62 (kept separately, not used in continuous series)
- Outright bars: 3,947,857; continuous bars: 2,631,580
- First bar (ET): 2019-05-05 18:03:00-04:00; last bar (ET): 2026-10-20 19:59:00-04:00
- Sessions in continuous series: 1,931

## Overlapping downloads

- 549,866 bars appear in more than one download; 0 of them differ in OHLCV (newer download kept).

## Integrity checks (all outright bars)

- OHLC inconsistent (high < max(O,C) or low > min(O,C)): 0
- Duplicate (symbol, timestamp): 0
- Volume <= 0: 0
- Prices off the 0.25 tick grid: 0

## RTH completeness (continuous series, 09:30-15:59 ET bar opens, 390 max)

Missing minutes mean no trade printed in that minute. In early MNQ (2019) that is mostly thin liquidity, not data loss.

| Year | Sessions with RTH | Full 390 | Median bars | Min bars |
|---|---|---|---|---|
| 2019 | 171 | 163 | 390 | 185 |
| 2020 | 259 | 247 | 390 | 210 |
| 2021 | 258 | 251 | 390 | 210 |
| 2022 | 258 | 250 | 390 | 210 |
| 2023 | 257 | 248 | 390 | 210 |
| 2024 | 259 | 249 | 390 | 210 |
| 2025 | 257 | 247 | 390 | 210 |
| 2026 | 207 | 201 | 390 | 210 |

Sessions with < 300 RTH bars (early closes / holidays / thin days): 65

2019-05-27 (185), 2019-07-03 (225), 2019-07-04 (198), 2019-09-02 (210), 2019-11-28 (210), 2019-11-29 (225), 2019-12-24 (225), 2020-01-20 (210), 2020-02-17 (210), 2020-05-25 (210), 2020-07-03 (210), 2020-09-07 (210), 2020-11-26 (210), 2020-11-27 (225), 2020-12-24 (225), 2021-01-18 (210), 2021-02-15 (210), 2021-05-31 (210), 2021-07-05 (210), 2021-09-06 (210), 2021-11-25 (210), 2021-11-26 (225), 2022-01-17 (210), 2022-02-21 (210), 2022-05-30 (210), 2022-06-20 (210), 2022-07-04 (210), 2022-09-05 (210), 2022-11-24 (210), 2022-11-25 (225), 2023-01-16 (210), 2023-02-20 (210), 2023-05-29 (210), 2023-06-19 (210), 2023-07-03 (225), 2023-07-04 (210), 2023-09-04 (210), 2023-11-23 (210), 2023-11-24 (225), 2024-01-15 (210), 2024-02-19 (210), 2024-05-27 (210), 2024-06-19 (210), 2024-07-03 (225), 2024-07-04 (210), 2024-09-02 (210), 2024-11-28 (210), 2024-11-29 (225), 2024-12-24 (225), 2025-01-20 (210), 2025-02-17 (210), 2025-05-26 (210), 2025-06-19 (210), 2025-07-03 (225), 2025-07-04 (210), 2025-09-01 (210), 2025-11-27 (210), 2025-11-28 (225), 2025-12-24 (225), 2026-01-19 (210), 2026-02-16 (210), 2026-05-25 (210), 2026-06-19 (210), 2026-07-03 (210), 2026-09-07 (210)

## Databento 'degraded' dates (UTC)

Databento flags 25 dates in the request window as degraded; 16 fall inside the MNQ continuous series:
2020-02-27, 2020-02-28, 2020-05-05, 2020-06-30, 2020-07-01, 2021-12-05, 2022-01-02, 2022-11-06, 2024-09-18, 2025-09-17, 2025-09-24, 2025-11-28, 2026-03-15, 2026-03-16, 2026-04-10, 2026-05-24

These are flagged in the `degraded_day` column. Consider excluding them from backtests or checking them by hand.

## Largest close-to-close 1m moves (same contract)

Check these against known events before trusting them; they could be real (news) or bad prints.

| ts (ET) | symbol | prev close -> close | move |
|---|---|---|---|
| 2025-04-06 18:00:00-04:00 | MNQM5 | 17486.25 -> 16700.25 | -4.49% |
| 2020-03-16 09:45:00-04:00 | MNQM0 | 7381.25 -> 7095.00 | -3.88% |
| 2020-03-01 18:00:00-05:00 | MNQH0 | 8547.50 -> 8277.50 | -3.16% |
| 2022-10-13 08:30:00-04:00 | MNQZ2 | 10883.50 -> 10551.50 | -3.05% |
| 2022-07-13 08:30:00-04:00 | MNQU2 | 11966.50 -> 11607.25 | -3.00% |
| 2025-02-02 18:00:00-05:00 | MNQH5 | 21571.25 -> 20988.75 | -2.70% |
| 2020-03-22 18:00:00-04:00 | MNQM0 | 6929.50 -> 6745.00 | -2.66% |
| 2022-11-10 08:30:00-05:00 | MNQZ2 | 10881.00 -> 11163.50 | +2.60% |
| 2022-02-27 18:00:00-05:00 | MNQH2 | 14191.25 -> 13828.00 | -2.56% |
| 2020-03-08 18:00:00-04:00 | MNQH0 | 8503.75 -> 8287.75 | -2.54% |

## Roll schedule

30 rolls. Rule: front = highest volume in the previous session.

| Effective session | From | To | Offset (pts) |
|---|---|---|---|
| 2019-06-18 | MNQM9 | MNQU9 | +27.00 |
| 2019-09-16 | MNQU9 | MNQZ9 | +24.25 |
| 2019-12-16 | MNQZ9 | MNQH0 | +28.25 |
| 2020-03-16 | MNQH0 | MNQM0 | -13.50 |
| 2020-06-16 | MNQM0 | MNQU0 | -14.25 |
| 2020-09-15 | MNQU0 | MNQZ0 | -13.00 |
| 2020-12-14 | MNQZ0 | MNQH1 | -1.00 |
| 2021-03-16 | MNQH1 | MNQM1 | -9.25 |
| 2021-06-14 | MNQM1 | MNQU1 | -8.25 |
| 2021-09-13 | MNQU1 | MNQZ1 | -5.75 |
| 2021-12-13 | MNQZ1 | MNQH2 | +6.00 |
| 2022-03-15 | MNQH2 | MNQM2 | -3.25 |
| 2022-06-14 | MNQM2 | MNQU2 | +29.25 |
| 2022-09-13 | MNQU2 | MNQZ2 | +83.00 |
| 2022-12-13 | MNQZ2 | MNQH3 | +116.50 |
| 2023-03-14 | MNQH3 | MNQM3 | +127.25 |
| 2023-06-13 | MNQM3 | MNQU3 | +183.75 |
| 2023-09-12 | MNQU3 | MNQZ3 | +198.25 |
| 2023-12-13 | MNQZ3 | MNQH4 | +210.50 |
| 2024-03-12 | MNQH4 | MNQM4 | +245.00 |
| 2024-06-18 | MNQM4 | MNQU4 | +273.50 |
| 2024-09-17 | MNQU4 | MNQZ4 | +231.75 |
| 2024-12-18 | MNQZ4 | MNQH5 | +297.75 |
| 2025-03-19 | MNQH5 | MNQM5 | +206.25 |
| 2025-06-17 | MNQM5 | MNQU5 | +227.75 |
| 2025-09-17 | MNQU5 | MNQZ5 | +238.50 |
| 2025-12-17 | MNQZ5 | MNQH6 | +236.75 |
| 2026-03-18 | MNQH6 | MNQM6 | +223.00 |
| 2026-06-16 | MNQM6 | MNQU6 | +299.75 |
| 2026-09-16 | MNQU6 | MNQZ6 | +290.00 |
