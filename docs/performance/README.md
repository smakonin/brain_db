# Database performance

## SELECT preview during the OpenBMI import

The [interim report](select/preview/README.md) covers 4,781 recordings across 11 releases. The median for three compressed signal blocks was 0.486 ms. Two of the five annotation counts took more than 15 seconds. [View the chart and measurements on the website](https://makonin.com/brain_db/select/preview/).

## Single-file import pilot

This pilot measures the cost of importing one primary recording file and its required sidecars into a fresh MariaDB database. A MATLAB file can yield several recordings. Each measurement covers all channels in the selected input, including auxiliary signals.

[All 15 dataset profiles (PDF)](benchmarks/benchmarks.pdf) · [Summary CSV](runs/performance.csv) · [LaTeX table](runs/performance.tex) · [Individual runs](runs/) · [Benchmark gallery](https://makonin.com/brain_db/benchmarks/)

![Completed measurements by dataset](benchmarks/overview.png)

## How to read the results

The pilot contains 13 completed imports across nine public collections. EEGMMI and BCIC IV-2b each have three independent runs. The other seven measurements are single observations. The OpenBMI trial was stopped before completion and is excluded. The five controlled collections need authorized input before a real-file benchmark. Dashes mark unavailable results. Synthetic test fixtures are excluded.

The HGD example stored 133 channels and 163,058,000 values in 638.172 seconds. Its estimated allocation was 313.98 MiB. The annotation query found 80 events in each of four classes. The EEGMMI example stored 64 channels and 1,280,000 values with a median load time of 8.055 seconds. Its estimated allocation was 2.92 MiB.

Subsequent imports into a shared database have a different starting state and durability configuration. Keep their timings separate from this pilot. The counts here describe the experiment only and do not track which collections have finished loading on a server.

The data are useful for checking that the loaders preserve different channel counts and annotation structures. Differences in file duration, signal representation, annotation density and background I/O limit comparisons between rows. These timings cannot establish that a format is faster or predict whole-dataset storage by simple multiplication.

## Inputs and measurement status

Follow [Check upload status](https://makonin.com/brain_db/status/) or open [status.sql](status.sql) in a MariaDB viewer. The query lists all 15 collections, including those without a committed recording. The percentage uses committed recordings and stays blank when the target is unknown. For OpenBMI release `100542`, 54 participants, two sessions and three tasks give 324 files. Training and test each contribute a task segment and two rest periods, giving a target of 1,944 recordings. Check the source manifest before treating a matching count as complete.

The [post-import SELECT benchmark](../../query_performance.py) will follow the OpenBMI import and inventory check. See the [full database protocol](../../README.md#benchmark-selects-after-the-complete-import) for the queries and timing definitions. The pilot query timings below describe a different workload.

| Collection | Primary example or required input | Benchmark image |
|---|---|---|
| BCIC IV-1 | BCICIV_calib_ds1a_1000Hz_cnt.txt with its header and cue file | [ASCII counts](benchmarks/BCICIV_1.png) |
| BCIC IV-2a | A01T.gdf | [Graz A](benchmarks/BCICIV_2a.png) |
| BCIC IV-2b | B0101T.gdf | [Graz B](benchmarks/BCICIV_2b.png) |
| BCIC IV-3 | S1.mat | [MEG trials](benchmarks/BCICIV_3.png) |
| BCIC IV-4 | sub1_comp.mat | [ECoG and glove channels](benchmarks/BCICIV_4.png) |
| EEGMMI | S001R04.edf | [Left and right hand imagery](benchmarks/EEGMMI.png) |
| CHB-MIT | chb01_03.edf with seizure summary | [Seizure recording](benchmarks/CHB-MIT.png) |
| DEAP | Authorized preprocessed MATLAB or supported .dat file required | [DEAP](benchmarks/DEAP.png) |
| SEED | Authorized trial matrices and labels required | [SEED](benchmarks/SEED.png) |
| Sleep-EDF | SC4001E0-PSG.edf with SC4001EC-Hypnogram.edf | [Sleep stages](benchmarks/Sleep-EDF.png) |
| TUEG | Authorized EDF file required | [Clinical EEG](benchmarks/TUEG.png) |
| HGD | train/1.edf | [High Gamma](benchmarks/HGD.png) |
| DREAMER | Authorized DREAMER.mat required | [EEG and ECG](benchmarks/DREAMER.png) |
| TUSZ | Authorized EDF with CSV annotations required | [Seizure annotations](benchmarks/TUSZ.png) |
| OpenBMI | sess01_subj01_EEG_MI.mat | [Motor imagery](benchmarks/OpenBMI.png) |

## Protocol

The shared SFU host has an Intel Core i7-4790 CPU, 31 GiB of usable memory and MariaDB 10.11.14. Python 3.12.3 runs the importer over a local Unix socket. The test server runs InnoDB with innodb_flush_log_at_trx_commit set to 2. Concurrent downloads and other activity were present. Caches were not cleared. The database allocation is an estimate from MariaDB table metadata after ANALYZE TABLE. A benchmark on a dedicated host with different durability settings may give different times.

| Metric | Definition |
|---|---|
| Files | Primary signal files. The JSON also counts companions and their bytes. |
| Channels | Minimum and maximum number of channels per recording. Auxiliary channels are included. |
| Values | Individual numeric channel samples across all imported blocks. A 64-channel sample frame contributes 64 values. |
| Events | All annotations including rest, cue, artifact and technical markers. This count need not equal a trial count. |
| Load | Elapsed seconds from source decoding through the final commit. Includes source hashing, compression and metadata. Excludes network download, schema setup, size estimation and query timing. |
| DB | Data plus index allocation in MiB across the 14 tables. Each fresh schema also has baseline empty-table overhead. |
| Query | Median milliseconds over five executions of the annotation-count query for that release. Each run reads all returned groups. |
| Repeats | The table reports the median of the run statistics. The CSV includes minimum and maximum load times. |

## Reproduce the table

Follow the [server setup and benchmarking instructions](../../README.md). The source JSON records the engine, version, source scope, rates, event counts, individual query times and query result. A companion CSV identifies the source and mapped channel labels, types, rates, units and calibration. Newer runs include a source manifest digest. The initial two-file pilot predates that extra field.

```bash
python performance.py docs/performance/runs
python benchmark_pages.py docs/performance/runs docs/performance/benchmarks
cd docs/performance/benchmarks
xelatex -interaction=nonstopmode -halt-on-error benchmarks.tex
```

The [original two-file pilot](performance-note.pdf) and [its reports](pilot/) remain a separate snapshot. Its six measurements are also included in the combined results. Do not count them twice.

## Example query

The timed query groups annotations by action, preserving unknown labels in a NULL group. The dataset and release are bound parameters. For the EEGMMI example, the measured response was eight left-hand cues, seven right-hand cues and 15 rest periods.

```sql
SELECT a.label, COUNT(*) AS event_count
FROM dataset d
JOIN dataset_release dr ON dr.dataset_id = d.dataset_id
JOIN recording r ON r.release_id = dr.release_id
JOIN annotation e ON e.recording_id = r.recording_id
LEFT JOIN action a ON a.action_id = e.action_id
WHERE d.acronym = 'EEGMMI' AND dr.version = '1.0.0'
GROUP BY a.label ORDER BY a.label;
```

The [implementation](../../brain_import/metrics.py) records all five measurements per run. The query covers metadata retrieval only. It excludes waveform decompression, epoch construction and model training.
