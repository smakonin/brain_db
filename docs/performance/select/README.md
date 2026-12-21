# SELECT performance after import

**SFU · 21 December 2026, 00:51 UTC · 30 trials per query**

The benchmark covered **5,411 recordings** and **605,827 annotations** across 11 releases. It began after the OpenBMI import finished. The release counts, source file counts and stored import fingerprints matched the import reports.

[Full report (PDF)](report.pdf) · [Dataset table](../README.md#dataset-imports) · [Individual timings](timings.csv)

Fetching three compressed signal blocks took **1.296 ms** at the median. Grouping annotations across the database took **777.461 ms** at the median. Each point in the chart represents one measured execution.

![SELECT latency on a logarithmic scale. Median times range from 1.296 milliseconds for signal blocks to 777.461 milliseconds for annotation counts.](latency.svg)

## Query timings

<!-- queries -->

| Query | Rows | Min (ms) | Median (ms) | P95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|
| Release counts | 11 | 3.520 | 4.470 | 5.677 | 5.682 |
| High-density EEG | 1,554 | 72.963 | 74.941 | 77.187 | 77.318 |
| Annotation counts | 55 | 776.471 | 777.461 | 785.176 | 1,113.208 |
| Signal blocks | 3 | 0.651 | 1.296 | 1.537 | 1.603 |

<!-- /queries -->

Each time covers the complete result, including transfer and fetching all rows. P95 is the 29th value when the 30 measurements are sorted from fastest to slowest.

## What the queries return

- **Release counts** gives the number of recordings for each dataset and release.
- **High-density EEG** finds recordings with at least 64 EEG channels sampled at 128 Hz or higher. Auxiliary channels do not count toward that threshold.
- **Annotation counts** groups all annotations into 55 combinations of release and action, including unlabelled events.
- **Signal blocks** fetches the first 32,768 samples on each of the first three EEG channels of the lowest eligible recording ID. The three blocks contained 361,117 compressed bytes. Decompression and further processing are outside the timed interval.

## How the benchmark ran

One client used a read-only transaction and a loopback TCP connection to MariaDB 10.11.14. Each query ran once to warm up, then 30 times in succession. The timer covered SQL execution, transfer and fetching rows through SQLAlchemy and PyMySQL. Connection setup and inventory verification ran outside the timed interval.

The host had an Intel Core i7-4790, 31.3 GiB of RAM and a 128 MiB InnoDB buffer pool. The MariaDB query cache was off. The operating system and InnoDB caches remained intact. These results describe repeated reads by one client. Concurrent users, remote connections and different signal windows can produce different timings.

The [mid-import preview](preview/README.md) used five trials and 4,781 recordings. The database contents, background activity and trial counts differed between the two runs. The preview cannot isolate the effect of concurrent imports.

## Reproduce and inspect

Review the [release inventory](expected.csv) against your own installation. The published inventory includes the authorized 12-participant DEAP subset. Use an authorized read-only connection and a new output path for each run.

```bash
python query_performance.py --expected docs/performance/select/expected.csv \
    --output reports/select.csv --timings reports/select-trials.csv --trials 30
```

From the repository root, rebuild the published chart and tables with the following commands. The scripts check the timing statistics and reconcile the import passes before writing the tables.

```bash
python docs/performance/select/plot.py docs/performance/select
python docs/performance/select/tables.py
cd docs/performance/select
xelatex -halt-on-error report.tex
```

The PDF uses Times New Roman. Its LaTeX tables can be included in another document that loads the `booktabs` package.

- [Dataset measurements](imports.csv) and [individual import passes](passes.csv)
- [Summary CSV](summary.csv), [120 measured trials](timings.csv) and [server settings](environment.json)
- [Latency chart](latency.svg) and [benchmark SQL](https://github.com/smakonin/brain_db/blob/main/query_performance.py)
- [Report source](report.tex), [dataset table](datasets.tex) and [SELECT table](queries.tex)
