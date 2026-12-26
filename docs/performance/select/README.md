## Query performance

**SFU · 21 December 2026, 17:59 UTC · 30 trials per query**

The benchmark covered **6,239 recordings** and **606,655 annotations** across 12 releases. It began after the DREAMER import finished. The 828 restricted DREAMER recordings contribute to the database queries and remain excluded from public BrainVis access.

[Full report (PDF)](report.pdf) · [Dataset table](../README.md#dataset-imports) · [Individual timings](timings.csv)

Fetching three compressed signal blocks took **0.342 ms** at the median. Grouping annotations across the database took **772.183 ms** at the median. Each point in the chart represents one measured execution.

![SELECT latency on a logarithmic scale. Median times range from 0.342 milliseconds for signal blocks to 772.183 milliseconds for annotation counts.](latency.svg)

### Query timings

<!-- queries -->

| Query | Rows | Min (ms) | Median (ms) | P95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|
| Release counts | 12 | 3.971 | 4.010 | 4.036 | 4.064 |
| High-density EEG | 1,554 | 77.154 | 79.322 | 80.338 | 95.160 |
| Annotation counts | 57 | 771.438 | 772.183 | 780.774 | 1,215.875 |
| Signal blocks | 3 | 0.325 | 0.342 | 0.435 | 0.642 |

<!-- /queries -->

Each time covers the complete result, including transfer and fetching all rows. P95 is the 29th value when the 30 measurements are sorted from fastest to slowest.

### What the queries return

- **Release counts** gives the number of recordings for each dataset and release.
- **High-density EEG** finds recordings with at least 64 EEG channels sampled at 128 Hz or higher. Auxiliary channels do not count toward that threshold.
- **Annotation counts** groups all annotations into 57 combinations of release and action, including unlabelled events.
- **Signal blocks** fetches the first 32,768 samples on each of the first three EEG channels of the lowest eligible recording ID. The three blocks contained 361,117 compressed bytes. Decompression and further processing are outside the timed interval.

### Reproduce the 1,554 EEG recordings

On **21 December 2026 at 17:59 UTC**, the high-density EEG query matched **1,554 of 6,239 recordings** across 12 releases. Only two releases contributed matches. Each qualifying channel had to be an EEG channel sampled at 128 Hz or higher.

| Dataset | Release | Qualifying EEG channels per recording | Recordings |
|---|---|---:|---:|
| EEGMMI | `1.0.0` | 64 | 1,526 |
| High Gamma Dataset (HGD) | `gin-edf-snapshot` | 128 | 28 |

Connect to `brain_db` with read access and paste either query into the MariaDB client, including the final semicolon. Each row represents one recording. The `channels` column counts qualifying EEG channels.

#### Search all loaded releases

This is the original benchmark query. It searches every release in your database, so additional imports can change the row count.

```sql
SELECT r.recording_id, COUNT(*) AS channels
FROM recording r
JOIN channel c USING (recording_id)
WHERE c.channel_type = 'EEG'
  AND c.fs_hz >= 128
GROUP BY r.recording_id
HAVING COUNT(*) >= 64
ORDER BY r.recording_id;
```

#### Check the original count on a larger database

Use this version to restrict the search to the two releases above. You can leave all other datasets in place.

```sql
SELECT r.recording_id, COUNT(*) AS channels
FROM recording r
JOIN channel c USING (recording_id)
JOIN dataset_release dr USING (release_id)
JOIN dataset d USING (dataset_id)
WHERE c.channel_type = 'EEG'
  AND c.fs_hz >= 128
  AND (
      (d.acronym = 'EEGMMI' AND dr.version = '1.0.0')
      OR (d.acronym = 'HGD' AND dr.version = 'gin-edf-snapshot')
  )
GROUP BY r.recording_id
HAVING COUNT(*) >= 64
ORDER BY r.recording_id;
```

With both releases complete and unchanged, the MariaDB client should report `1554 rows in set`. If the count differs, check the release names, versions and recording counts against the table above. Recording IDs can vary with import order.

The filtered query checks the count. To repeat the timing experiment, use the original query through `query_performance.py` with the full 12-release inventory. The extra joins and filters change the work MariaDB performs.

### How the benchmark ran

One client used a read-only transaction and a loopback TCP connection to MariaDB 10.11.14. Each query ran once to warm up, then 30 times in succession. The timer covered SQL execution, transfer and fetching rows through SQLAlchemy and PyMySQL. Connection setup and inventory verification ran outside the timed interval.

The host had an Intel Core i7-4790, 31.3 GiB of RAM and a 128 MiB InnoDB buffer pool. The MariaDB query cache was off. The operating system and InnoDB caches remained intact. These results describe repeated reads by one client. Concurrent users, remote connections and different signal windows can produce different timings.

The [previous 30-trial run](https://github.com/smakonin/brain_db/tree/23b62bb490d0172138f53b0c3a14b01a277d32d0/docs/performance/select) covered 5,411 recordings before DREAMER was added. The [mid-import preview](preview/README.md) used five trials and 4,781 recordings. Differences in the database contents and background activity limit comparisons between runs.

### Reproduce and inspect

Review the [release inventory](expected.csv) against your own installation. The published inventory includes DREAMER 1.0.2 and the authorized 12-participant DEAP subset. Use an authorized read-only connection and a new output path for each run.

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
