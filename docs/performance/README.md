# Database performance

The SFU import produced **6,239 recordings** totalling **5,249.45 hours** from **2,856 primary files** across ten public collections, DREAMER and the authorized DEAP subset. The 3,175,830 signal blocks total **588.04 GiB** before compression and **205.93 GiB** after compression, a **2.86×** ratio and **64.98%** storage savings. MariaDB’s estimated allocation grew by **226.29 GiB** during the imports.

[Two-page report (PDF)](select/report.pdf) · [All 15 profiles (PDF)](select/profiles/benchmarks.pdf) · [Query performance](select/README.md) · [MOABB classification](classification/) · [Dataset CSV](select/imports.csv) · [LaTeX table](select/datasets.tex)

## Dataset imports

Recording hours measure signal duration. Load time measures import time rounded up to whole minutes. For example, **01h12** means 1 hour and 12 minutes. A dash marks an unavailable or inapplicable value.

<!-- datasets -->

| Dataset | Format | Subj. | Rec. | Ch. | Hz | Rec. Hours | Load time | Comp. (MiB) | Ratio | Savings |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BCI IV-1 | TSV | 4 | 14 | 59 | 1000 | 8.21 | 00h33 | 2,331 | 1.43× | 29.9% |
| BCI IV-2a | GDF | 9 | 18 | 25 | 250 | 13.39 | 00h12 | 720 | 3.19× | 68.6% |
| BCI IV-2b | GDF | 9 | 45 | 6 | 250 | 26.28 | 00h24 | 406 | 2.66× | 62.5% |
| BCI IV-3 | MAT | 2 | 467 | 10 | 400 | 0.13 | 00h05 | 14 | 1.03× | 2.9% |
| BCI IV-4 | MAT | 3 | 6 | 48–69 | 1000 | 0.50 | 00h03 | 203 | 1.83× | 45.5% |
| EEGMMI | EDF+ | 109 | 1,526 | 64 | 128/160 | 48.53 | 00h41 | 2,468 | 2.75× | 63.7% |
| CHB-MIT | EDF | 23 | 686 | 22–38 | 256 | 982.94 | 03h06 | 31,842 | 2.74× | 63.5% |
| DEAP (subset) | DAT | 12 | 480 | 40 | 128 | 8.40 | 00h23 | 1,049 | 1.13× | 11.2% |
| SEED | MAT | 0 | 0 | — | — | — | — | — | — | — |
| Sleep-EDF | EDF | 100 | 197 | 5–7 | 1/10/100 | 3,849.04 | 00h48† | 6,742 | 2.47× | 59.4% |
| TUEG | EDF | 0 | 0 | — | — | — | — | — | — | — |
| HGD | EDF+ | 14 | 28 | 133 | 500 | 28.70 | 01h14 | 11,624 | 2.25× | 55.6% |
| DREAMER | MAT | 23 | 828 | 16 | 128/256 | 30.83 | 00h06 | 429 | 3.79× | 73.6% |
| TUSZ | EDF | 0 | 0 | — | — | — | — | — | — | — |
| OpenBMI | MAT | 54 | 1,944 | 62–66 | 1000 | 252.51 | 11h26 | 153,046 | 2.98× | 66.4% |
| **Total** | **—** | **362** | **6,239** | **—** | **—** | **5,249.45** | **18h55†** | **210,873** | **2.86×** | **65.0%** |

<!-- /datasets -->

**Ch.** counts channels per recording, including auxiliary channels. **Hz** lists the distinct sampling frequencies stored for those channels. A slash separates individual rates. The [sampling frequency query](select/rates.sql) reads channel metadata for each release.

Each [dataset profile](select/profiles/benchmarks.pdf) shows sampling rates, units and confidence by channel. The [channel CSV](select/channel_rates.csv) includes native labels, unit sources, confidence, references, calibration notes and counts from the [channel metadata query](select/channel_rates.sql). Timing and allocation figures describe the original imports before the metadata upgrade.

**Verified** means the file, decoder, documentation or dataset team establishes the scale. **Inferred** marks a plausible unit without direct confirmation for that field, including the DEAP subset’s GSR in Ω. **Unknown** means the physical scale is unresolved.

For OpenBMI, a [project collaborator](https://github.com/PatternRecognition/OpenBMI/issues/53#issuecomment-814588946) confirmed µV for the continuous task EEG field `x`. Its 0.1 µV resolution is already reflected in the samples. Resting EEG shares the acquisition and resolution. The [MOABB reader](https://github.com/NeuroTechX/moabb/blob/5b9fa1eb9a2eea0015ab7a39136c39ecbebaed40/moabb/datasets/Lee2019.py#L148-L172) treats EMG as µV. Both remain inferred. The CSV separates task and rest using `signal_scope`.

**Units** describe calibrated values. The profiles display `uV` as µV and `DegC` as °C. V means volts and fT means femtotesla. **Unspecified** means the database has no unit for that channel. **Uncalibrated** marks CHB-MIT separators with no valid calibration. Sleep-EDF’s `ID+M-E` identifies a marker code. A blank unit in the CSV does not establish that a signal is dimensionless.

- **EEGMMI** has 36 recordings at 128 Hz and 1,490 at 160 Hz.
- **DREAMER** has EEG at 128 Hz and ECG at 256 Hz.
- **Sleep-EDF** has EEG at 100 Hz. Auxiliary channels also use 1 Hz and 10 Hz.

SEED, TUEG and TUSZ have no imported recordings. Their sampling frequencies are unmeasured. The SEED loader expects 200 Hz. The Temple loaders read the rate from each EDF channel.

**Format** identifies the signal files used for the import or expected for unloaded datasets. BCI IV-1 stores tab-separated values (TSV) in ASCII `.txt` files. MAT means MATLAB (`.mat`) and DAT refers to the preprocessed DEAP subset (`.dat`). EEGMMI and HGD use EDF+ files with embedded annotations. Sleep-EDF pairs EDF signals with EDF+ sleep stages. TUSZ requires separate CSV or CSV_BI annotations.

**Subj.** counts distinct human subjects within each dataset. The total sums these counts. A person in more than one dataset may count more than once. **Rec.** counts recordings, including the six synthetic recordings in BCI IV-1 alongside eight recordings from four human subjects.

**Rec. Hours** gives total recording hours, including synthetic recordings. Divide each channel’s sample count by its sampling rate, take the longest channel duration in each recording, add those durations and convert seconds to hours. The [recordings query](select/recordings.sql) returns subject counts and durations.

**Comp. (MiB)** gives the compressed size of the stored signal blocks, rounded to the nearest whole MiB. **Ratio** is the compression ratio, calculated by dividing uncompressed signal bytes by compressed bytes. **Savings** gives the percentage of the original signal space saved. A ratio of 2.00× corresponds to 50.0% savings. Totals use the combined byte and time measurements before rounding.

Individual profiles and the [dataset CSV](select/imports.csv) retain uncompressed signal size, estimated DB growth and more precise load times. The [storage query](select/storage.sql) reproduces the compression measurements.

**Load time** includes decoding, source hashing, compression, inserts and commits. It excludes download time. EEGMMI includes the initial recording and a later pass that skipped that recording. Sleep-EDF resumed after 71 recordings and imported the remaining 126. The totals count each recording once.

**DB growth** estimates the change in data and index allocation across 14 shared tables. Imports can reuse reserved space, and allocation statistics can lag inserts. DREAMER stores **428.59 MiB** of compressed signals while reported allocation grew by **3.05 MiB**. The total excludes the 32,768-byte change between OpenBMI and DREAMER imports.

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
