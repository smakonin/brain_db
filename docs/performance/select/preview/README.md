# Query performance preview

**20 December 2026 · 18:27 UTC · OpenBMI import in progress**

The SFU database held **4,781 recordings across 11 releases** when the read transaction began. MariaDB estimated **170.82 GiB** of data and index space across 14 tables.

Fetching three compressed signal blocks took a median of **0.486 ms**. Counting annotations across all releases took **18.39 and 15.05 seconds** on the first two measured executions, then about **0.60 seconds** on each of the last three. The import continued during the test. These measurements alone cannot identify the cause of the delay.

![Individual SELECT timings in milliseconds. Signal blocks were fastest. The maximum for annotation counts was over 30 times its median.](latency.svg)

## Five executions per query

| Query | Rows | Min (ms) | Median (ms) | Max (ms) |
|---|---:|---:|---:|---:|
| Release counts | 11 | 4.394 | **11.479** | 14.414 |
| High-density EEG | 1,554 | 64.125 | **64.744** | 70.039 |
| Annotation counts | 55 | 596.518 | **600.777** | 18,390.380 |
| Signal blocks | 3 | 0.414 | **0.486** | 0.688 |

The table gives elapsed time for the entire result. With five trials the nearest-rank 95th percentile equals the maximum. The [completed benchmark](https://makonin.com/brain_db/performance/#query-performance) uses 30 measured executions per query. See the [dataset table](https://makonin.com/brain_db/benchmarks/#dataset-imports) for recording counts, channel ranges, load times and storage.

## What each query returns

- **Release counts** groups recordings by dataset and release.
- **High-density EEG** finds recordings with at least 64 EEG channels sampled at 128 Hz or higher.
- **Annotation counts** returns one row for each of 55 release and action groups.
- **Signal blocks** retrieves the first 32,768 samples from each of the first three EEG channels of one eligible recording. The three blocks contain 361,117 compressed bytes.

## Snapshot and method

The snapshot includes nine complete public collections, **1,314 of 1,944 expected OpenBMI recordings** and the approved 480-trial DEAP subset. SEED, DREAMER, TUEG and TUSZ had no recordings. The same read-only snapshot served every query, even as new recordings arrived.

One client on the database host used SQLAlchemy and PyMySQL over loopback TCP. Each query ran once to warm up, then five times in succession. Timing includes execution, transfer and fetching every row. It excludes connection setup and decompression. MariaDB 10.11.14 had its query cache disabled and a 128 MiB InnoDB buffer pool. Caches remained intact.

## Download the measurements

[Summary CSV](summary.csv) · [20 individual timings](timings.csv) · [Release inventory](expected.csv) · [Server settings](environment.json) · [Chart](latency.svg) · [SQL and benchmark code](https://github.com/smakonin/brain_db/blob/main/query_performance.py)
