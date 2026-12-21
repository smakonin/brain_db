# Database performance

The SFU import produced **6,239 recordings** from **2,856 primary files** across ten public collections, DREAMER and the authorized DEAP subset. The 3,175,830 signal blocks total **588.04 GiB** before compression and **205.93 GiB** after compression, a **2.86×** ratio and **64.98%** storage savings. MariaDB’s estimated allocation grew by **226.29 GiB** during the imports.

[Two-page report (PDF)](select/report.pdf) · [All 15 profiles (PDF)](select/profiles/benchmarks.pdf) · [Query performance](select/README.md) · [Dataset CSV](select/imports.csv) · [LaTeX table](select/datasets.tex)

## Dataset imports

Channels are counted per recording, including auxiliary signals. A range shows the lowest and highest counts in that dataset. Times use hours, minutes and seconds. A dash means no measurement is available.

<!-- datasets -->

| Dataset | Recordings | Channels | Load time | DB growth (MiB) | Uncompressed (MiB) | Compressed (MiB) | Compression ratio | Storage savings |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BCI IV-1 | 14 | 59 | 00:32:54 | 3,089.02 | 3,326.80 | 2,331.13 | 1.43× | 29.93% |
| BCI IV-2a | 18 | 25 | 00:11:35 | 797.27 | 2,297.72 | 720.45 | 3.19× | 68.64% |
| BCI IV-2b | 45 | 6 | 00:23:31 | 426.88 | 1,082.50 | 406.43 | 2.66× | 62.45% |
| BCI IV-3 | 467 | 10 | 00:04:42 | 72.00 | 14.25 | 13.84 | 1.03× | 2.92% |
| BCI IV-4 | 6 | 48–69 | 00:02:46 | 288.02 | 371.55 | 202.63 | 1.83× | 45.46% |
| EEGMMI | 1,526 | 64 | 00:40:09 | 2,905.09 | 6,790.38 | 2,467.91 | 2.75× | 63.66% |
| CHB-MIT | 686 | 22–38 | 03:05:19 | 37,426.48 | 87,265.48 | 31,841.66 | 2.74× | 63.51% |
| DEAP (subset) | 480 | 40 | 00:22:37 | 993.52 | 1,181.25 | 1,048.89 | 1.13× | 11.21% |
| SEED | 0 | — | — | — | — | — | — | — |
| Sleep-EDF | 197 | 5–7 | 00:47:07† | 9,388.08 | 16,620.44 | 6,742.00 | 2.47× | 59.44% |
| TUEG | 0 | — | — | — | — | — | — | — |
| HGD | 28 | 133 | 01:13:28 | 11,209.03 | 26,206.14 | 11,623.70 | 2.25× | 55.65% |
| DREAMER | 828 | 16 | 00:05:14 | 3.05 | 1,625.95 | 428.59 | 3.79× | 73.64% |
| TUSZ | 0 | — | — | — | — | — | — | — |
| OpenBMI | 1,944 | 62–66 | 11:25:30 | 165,120.67 | 455,367.39 | 153,045.62 | 2.98× | 66.39% |
| **Total** | **6,239** | **—** | **18:54:52†** | **231,719.09** | **602,149.85** | **210,872.86** | **2.86×** | **64.98%** |

<!-- /datasets -->

**Uncompressed** is the size of the numeric samples passed to zlib, including auxiliary channels. Each block contributes its sample count multiplied by the byte width of its stored data type. This accounts for mixed sample widths within a recording. File headers, source archives and annotations are excluded.

**Compressed** is the sum of the stored zlib block lengths. **Compression ratio** divides uncompressed bytes by compressed bytes. One MiB is 1,048,576 bytes.

**Storage savings** shows the percentage of signal space saved by compression. It equals 100 × (uncompressed bytes − compressed bytes) / uncompressed bytes. A 2.00× ratio saves 50% of the original space. The total uses combined byte counts before rounding.

The [storage query](select/storage.sql) calculates both sizes, the ratio and the percentage saved for each release. The [dataset CSV](select/imports.csv) includes exact byte counts, with ratios and savings percentages to six decimal places.

**DB growth** estimates the change in data and index allocation across 14 shared tables during each import. MariaDB statistics can lag inserts, and imports can reuse reserved space. For example, DREAMER contains **428.59 MiB** of compressed signals while reported allocation grew by **3.05 MiB**. The total excludes a 32,768-byte change between the OpenBMI and DREAMER imports. DB growth is separate from the signal compression calculation.

**Load time** includes decoding, source hashing, compression, inserts and commits. It excludes download time. EEGMMI includes the initial recording and a later pass that skipped that recording. Sleep-EDF resumed after 71 recordings and imported the remaining 126. The totals count each recording once.

**† Approximate time.** The first Sleep-EDF pass ended before its report was saved. The job log records 19 minutes 53 seconds for that pass. The retry took 27 minutes 14 seconds. Its first pass added an estimated 2,863 MiB, measured between the preceding and following allocation snapshots. The import audit confirmed that only Sleep-EDF added recordings in that interval. Time spent importing HGD between the two passes is excluded.

**DREAMER 1.0.2** contains 414 trials from 23 participants. Each trial contributes a baseline recording and a stimulus recording, for 828 recordings in total. A read-back check matched all 255,739,392 signal samples and all 414 sets of valence, arousal and dominance ratings to the source file. The 14 EEG channels retain their 128 Hz sampling rate and the two ECG channels retain theirs at 256 Hz. DREAMER and the 480 trials in the 12-participant DEAP subset are restricted and excluded from the public BrainVis viewer.

BCI IV-1 includes six synthetic recordings. BCI IV-3 contains MEG trials and BCI IV-4 contains ECoG data. Each OpenBMI file contributes six recordings, including the rest segments before and after each training and test block.

[Per-dataset measurements](select/imports.csv) · [Import passes and allocation boundaries](select/passes.csv) · [LaTeX table](select/datasets.tex)

## Query performance

The [query report](select/README.md) covers 30 executions of each of four queries on all 6,239 recordings. The median for three signal blocks was **0.342 ms**. Grouping annotations across releases took **772.183 ms** at the median. The [earlier five-trial preview](select/preview/README.md) preserves the measurements from the OpenBMI import.

## Single-file import pilot

This pilot measures the cost of importing one primary recording file and its required sidecars into a fresh MariaDB database. A MATLAB file can yield several recordings. Each measurement covers all channels in the selected input, including auxiliary signals.

[Single-file pilot profiles (PDF)](benchmarks/benchmarks.pdf) · [Pilot CSV](runs/performance.csv) · [LaTeX table](runs/performance.tex) · [Individual runs](runs/)

![Completed measurements by dataset](benchmarks/overview.png)

## How to read the results

The pilot contains 13 completed imports across nine public collections. EEGMMI and BCIC IV-2b each have three independent runs. The other seven measurements are single observations. The OpenBMI pilot stopped before completion. The pilot did not include controlled collections or synthetic fixtures. Dashes mark unavailable results for that earlier experiment.

The HGD example stored 133 channels and 163,058,000 values in 638.172 seconds. Its estimated allocation was 313.98 MiB. The annotation query found 80 events in each of four classes. The EEGMMI example stored 64 channels and 1,280,000 values with a median load time of 8.055 seconds. Its estimated allocation was 2.92 MiB.

Subsequent imports into a shared database have a different starting state and durability configuration. Keep their timings separate from this pilot. The counts here describe the experiment only and do not track which collections have finished loading on a server.

The data are useful for checking that the loaders preserve different channel counts and annotation structures. Differences in file duration, signal representation, annotation density and background I/O limit comparisons between rows. These timings cannot establish that a format is faster or predict whole-dataset storage by simple multiplication.

## Inputs and measurement status

Follow [Check upload status](https://makonin.com/brain_db/status/) or open [status.sql](status.sql) in a MariaDB viewer. The query lists all 15 collections, including those without a committed recording. The percentage uses committed recordings and stays blank when the target is unknown. For OpenBMI release `100542`, 54 participants, two sessions and three tasks give 324 files. Training and test each contribute a task segment and two rest periods, giving a target of 1,944 recordings. Check the source manifest before treating a matching count as complete.

The [post-import SELECT benchmark](../../query_performance.py) ran after the OpenBMI import and inventory check. See the [full database protocol](../../README.md#benchmark-selects-after-the-complete-import) for the queries and timing definitions. The pilot query timings below describe a different workload.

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
