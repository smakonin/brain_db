# brain_db

Store multichannel EEG, MEG, ECoG and auxiliary signals in MariaDB. Each of the 15 datasets has its own Python script. Run the script to download public files, validate a local recording or import the data. The scripts never download or upload data when you clone the repository.

[Database tables](https://makonin.com/brain_db/tables/) · [Database diagram (PDF)](docs/brain_db_erd.pdf) · [LaTeX source](docs/brain_db_erd.tex) · [SQL schema](brain_db.sql) · [Performance report](docs/performance/) · [Import benchmarks](docs/performance/benchmarks/benchmarks.pdf) · [Two-file pilot](docs/performance/performance-note.pdf)

The canonical schema has 14 unprefixed tables. Each recording belongs to a dataset release, a pseudonymous subject and a use policy. Channels have independent sampling rates, calibration and units. The signal store retains the reader's numeric representation in compressed blocks. Event times are relative to recording start. An unknown class remains unknown.


[Search the documentation](https://makonin.com/brain_db/) · [Python API](https://makonin.com/brain_db/api/) · [Train and test](https://makonin.com/brain_db/training/) · [MIT licence](LICENSE)

Use [remote_brain.py](examples/remote_brain.py) to [query SFU’s MariaDB database from your workstation](https://makonin.com/brain_db/remote/) with the full `BrainDB` library. The script opens an SSH tunnel and uses MariaDB Unix socket authentication by default. Use `--db-password` for a separate MariaDB login.

## Run BrainVis after importing recordings

[BrainVis setup and Nginx installer](BrainVis/README.md) · [Searchable setup guide](https://makonin.com/brain_db/brainvis/)

Browse scans in your own MariaDB installation, choose channels, scrub through the signal and jump to source annotations. BrainVis uses four optional read-only views. It can show any subset of the ten supported public releases. The site operator chooses where to host the viewer. GitHub Pages only hosts the documentation.

## Install and run the Python library

Use Python 3.11 or later with Git installed. These commands create an environment on macOS or Linux and run the offline demo.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install "git+https://github.com/smakonin/brain_db.git"
python3 -m brain_db --help
python3 -m brain_db demo
```

The demo returns four synthetic epochs with shape `(4, 3, 256)`. Any script using this Python environment can import the library from any directory.

```python
from brain_db import BrainDB

with BrainDB.demo() as db:
    print(db.datasets())
```

See the [installation guide](https://makonin.com/brain_db/install/) for Windows, notebooks, IDEs, upgrading and a standalone script.

## Read an existing database

Set `BRAIN_DATABASE_URL` to an authorized read-only database connection. Run `python3 -m brain_db datasets` to list imported releases. The example below uses the EEGMMI run installed in step 4.

```python
from brain_db import BrainDB

with BrainDB() as db:
    print(db.datasets())
    data = db.epochs(
        datasets="EEGMMI", runs="04", labels=["MI:left", "MI:right"],
        channels=["C3", "Cz", "C4"], tmin=0, tmax=2, fs=128, unit="uV",
    )
    print(data.X.shape, data.y.shape)  # examples × channels × samples, labels
```

Use `db.window()` for an interval, `db.batches()` to stream examples, and `data.split(seed=42)` for disjoint participant groups when at least two participants are available. To combine corpora set `datasets=["EEGMMI", "BCICIV_1"]` and remove the run filter. Review reference and montage differences before combining recordings. See [the example classifier](examples/motor_imagery.py).

For a reproducible comparison with MOABB, see the [EEGMMI classification results](https://makonin.com/brain_db/performance/#moabb-classification) and [experiment script and instructions](docs/performance/classification/). The experiment needs only 60 public EEGMMI recordings.

## 1. Prepare a new Ubuntu server

These instructions target Ubuntu 24.04, MariaDB 10.11, Python 3.12 and a local Unix socket. Use a host and storage location approved for the chosen datasets. Keep database files, backups, keys, data directories and reports private. Check disk space for all source archives, extracted files, database tables, transaction logs and backups. The ten downloadable collections together can require hundreds of GB. Run one collection first and measure actual usage.

As the server administrator, install the packages and create an unprivileged operating system account. Skip account creation if it already exists.

```bash
sudo apt-get update
sudo apt-get install -y mariadb-server mariadb-client python3 python3-venv git openssl unzip tmux openssh-client rsync
sudo systemctl enable --now mariadb
sudo systemctl is-active mariadb
sudo mariadb -e "SELECT VERSION(), @@socket, @@datadir, @@max_allowed_packet;"
df -h /home /var/lib/mysql
sudo adduser --disabled-password --gecos "" brain_loader
```

Keep MariaDB local. There is no need to expose port 3306. The [Unix socket authentication plugin](https://mariadb.com/docs/server/reference/plugins/authentication-plugins/authentication-plugin-unix-socket) verifies the local OS account. On a managed host ask the administrator to provision an equivalent account and database. Keep database administration separate from routine loading.

Clone the public repository. The example copies a clean snapshot to the loader account without sharing personal SSH credentials. Run the remaining administrator commands from the clone root.

```bash
git clone https://github.com/smakonin/brain_db.git
cd brain_db
git config core.hooksPath .githooks
sudo install -d -m 700 -o brain_loader -g brain_loader /home/brain_loader/brain_db
git archive HEAD | sudo -u brain_loader tar -x -C /home/brain_loader/brain_db
```

For an existing checkout use the current checkout directly if its owner is the authorized loader. Enable the hook in every Git clone. The Git ignore rules exclude raw data. The hook also rejects forced staging under datasets/ except the two tracked README files. Keep raw files out of other directories. Git hooks can be bypassed and do not enforce database permissions.

## 2. Install the schema once

### Existing 14-table installation

For a database that already has `recording` and `channel`, back up the channel metadata, pause imports and use the updated checkout with the Python dependencies from step 3. Set `BRAIN_DATABASE_URL` privately for a database administrator with SELECT, ALTER and UPDATE privileges. Review the database name, DDL and row counts before applying the upgrade.

```bash
python migrate_units.py
python migrate_units.py --apply
python migrate_units.py
```

The final preview should report zero pending rows. MariaDB commits the schema change separately. Repeating the command resumes the metadata update and preserves previously reviewed rows. It recognizes the original public releases, DREAMER 1.0.2 and the approved DEAP mirror imported by reader 1.0. Other releases keep unknown provenance until reviewed. The migration leaves signal blocks, gains and offsets untouched. Restore the normal account and reopen clients before resuming work. Skip the fresh installation below.

### Fresh installation

**Use a new empty database.** An older installation with an eeg table and 18 node columns cannot be upgraded by applying this SQL on top. Keep any existing service intact. Choose a fresh schema name and adjust both grants and the connection URL if brain_db is already taken. Do not continue if CREATE DATABASE fails.

```bash
sudo mariadb -e "CREATE DATABASE brain_db CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;" &&
sudo mariadb brain_db < brain_db.sql &&
sudo mariadb brain_db < brain_db_user.sql
sudo mariadb brain_db -e "SHOW TABLES; SHOW GRANTS FOR 'brain_loader'@'localhost';"
```

The installation grants SELECT and INSERT on brain_db and UPDATE only on channel.n_samples. It contains no password. For a different local account change the user in brain_db_user.sql and the connection URL. If an account already exists, have the administrator review its authentication method and apply just the required grants.

## 3. Prepare the loader environment

Enter the loader account and run these commands. The subject key keeps participant tokens stable across imports. Generate it once and back it up separately in protected storage. Rotating or losing this key changes subject tokens and duplicate detection.

```bash
sudo -iu brain_loader
cd ~/brain_db
umask 077
python3 -m venv ~/.venvs/brain_db
source ~/.venvs/brain_db/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
mkdir -p ~/.config/brain_db
chmod 700 ~/.config/brain_db
if [ ! -e ~/.config/brain_db/subject.key ]; then
    openssl rand -hex 32 > ~/.config/brain_db/subject.key
fi
chmod 600 ~/.config/brain_db/subject.key
mariadb brain_db -e "SELECT CURRENT_USER(); SHOW TABLES;"
```

Save the following shell settings in a private file or repeat them in each new session. Substitute the socket returned in step 1 if different.

```bash
cd ~/brain_db
umask 077
source ~/.venvs/brain_db/bin/activate
export BRAIN_SUBJECT_KEY="$(cat ~/.config/brain_db/subject.key)"
export BRAIN_DATABASE_URL='mysql+pymysql://brain_loader@localhost/brain_db?unix_socket=/run/mysqld/mysqld.sock'
```

## 4. Check one file before starting a large import

```bash
python load_eegmmi.py --help
python load_eegmmi.py --download-only --sample
python load_eegmmi.py --input-file datasets/EEGMMI/S001/S001R04.edf
python load_eegmmi.py --input-file datasets/EEGMMI/S001/S001R04.edf --upload --release 1.0.0
```

The first load without --upload uses temporary SQLite. The final command writes one recording to MariaDB. Expect 64 channels, 20,000 samples per channel and 30 annotations in this file. Repeat the last command and check for one skipped recording and zero new recordings. The full EEGMMI import will also skip this file with the same key, release and policy.

| Option | Behaviour |
|---|---|
| --download-only | Fetch and extract the supported source files, then exit. |
| --download | Fetch before reading. Combine with --upload to persist the data. |
| --sample | Limit the download to an example or the first BCI archive. Existing local files are still discovered. Use --input-file to restrict an import. |
| --data-dir PATH | Override the script's dataset directory. Use a separate root for each collection. |
| --input-file PATH | Read one source with its companion files. |
| --limit-files N | Read the first N sorted primary files. One source may contain several recordings. |
| --release ID | Identify a specific source release or frozen snapshot. Required for uploads. |
| --policy PATH | Read a JSON object describing approved use. The ten public collections default to `public`. Controlled and unknown collections default to `restricted`. |
| --stats-dir PATH | Choose where to write timing, query and mapping reports. Default is reports/. |
| --analyze | Refresh MariaDB allocation estimates after a load. Use only with appropriate privileges in an isolated benchmark database. |

## 5. Load all ten public collections

The `public` tier means the source is downloadable without prior approval. It does not grant redistribution rights. Check the source terms and use `--policy` for any stricter local requirements. A supplied `access_tier` overrides the default. For older imports, a database administrator can use `python classify_public.py` with an authorized `BRAIN_DATABASE_URL`. Review the counts and add `--apply` to update. The loader grants alone cannot change policy links. This changes links to the old empty default only for the ten releases below. It preserves custom policies and the signal data. A previous explicit policy containing only `{"access_tier":"restricted"}` is indistinguishable from the old default. Use repeated `--dataset EEGMMI` style options to select only the releases that should change.

Review source licences and citation requirements first. Run these commands as the loader from the repository root with the environment in step 3. The batch stops at the first error. Use a persistent terminal such as tmux for long jobs. To download separately, run each script with --download-only and later omit --download from the upload step. Avoid two simultaneous jobs for the same collection.

```bash
(
set -e
python load_bciciv1.py  --download --upload --release 2008-ascii-1000Hz
python load_bciciv2a.py --download --upload --release 2008-gdf
python load_bciciv2b.py --download --upload --release 2008-gdf
python load_bciciv3.py  --download --upload --release 2008-mat
python load_bciciv4.py  --download --upload --release 2008-mat
python load_eegmmi.py   --download --upload --release 1.0.0
python load_chbmit.py   --download --upload --release 1.0.0
python load_sleep_edf.py --download --upload --release 1.0.0
python load_hgd.py      --download --upload --release gin-edf-snapshot
python load_openbmi.py  --download --upload --release 100542
)
```

| Directory under datasets/ | Input and interpretation |
|---|---|
| BCICIV_1 | [BCI Competition IV](https://www.bbci.de/competition/iv/) ASCII counts, headers and calibration markers. All 59 channels at 1,000 Hz with 0.1 µV per count. Cases c, d and e are synthetic. Evaluation labels are unknown. The loader flags duplicated x/y vectors. |
| BCICIV_2a | Graz A GDF with 22 EEG and 3 EOG channels. MNE returns volts. |
| BCICIV_2b | Graz B GDF with 3 bipolar EEG and 3 EOG channels. Keep the session and evaluation partition. |
| BCICIV_3 | MATLAB training cells grouped by direction and unlabeled MEG trials. One recording per trial. |
| BCICIV_4 | MATLAB ECoG train and test matrices. Five glove channels accompany training. Electrode order is scrambled. |
| EEGMMI | [PhysioNet EEGMMI](https://physionet.org/content/eegmmidb/1.0.0/) EDF+. Labels depend on run. Imagined unilateral hand movement uses runs 4, 8 and 12. |
| CHB-MIT | [PhysioNet CHB-MIT](https://physionet.org/content/chbmit/1.0.0/) EDF and per-case summaries. Preserve duplicate channel names by ordinal. Cases 01 and 21 share a subject. |
| Sleep-EDF | [PhysioNet Sleep-EDF Expanded](https://physionet.org/content/sleep-edfx/1.0.0/) PSG and corresponding hypnogram, including differing channel rates. An unknown-stage interval starting beyond the signal is preserved in `recording.details.annotations_outside_signal` and excluded from labelled windows. Intervals extending past the end retain their source times and an overrun flag. |
| HGD | [High Gamma](https://web.gin.g-node.org/robintibor/high-gamma-dataset/) train and test EDF directories, including auxiliary signals. |
| OpenBMI | [GigaDB 100542](https://doi.org/10.5524/100542) MATLAB files for MI, ERP and SSVEP. Preserve available EMG and rest arrays. Derived epoch matrices are not duplicated. |

The public downloaders fetch the signal distributions used by these readers. Third-party mirrors, challenge answer keys and alternative encodings are outside this download set. PhysioNet files are checked against the publisher's SHA-256 list. BCI ZIP extraction checks CRC during decompression. HGD and OpenBMI use the source HTTP response length where available. Preserve the snapshot and its provenance for a reproducible study.

## 6. Load the five controlled collections

Obtain permission first. TUEG and TUSZ support authenticated downloads through Temple. For manual imports, extract authorized files into the directories below. Keep the original subdirectories and sidecars. Store the agreement references and approved terms in a separate policy file per collection.

| Directory | Required source files |
|---|---|
| [DEAP](https://research.utwente.nl/en/publications/deap-a-database-for-emotion-analysis-using-physiological-signals/) | Preprocessed MATLAB files such as s01.mat or the supported numeric layout of the original Python .dat files. Supply only one encoding per participant. The reader never executes a pickle. |
| [SEED](https://bcmi.sjtu.edu.cn/home/seed/downloads.html) | Original SEED preprocessed EEG trial files, e.g. 1_20131027.mat, and label.mat in the same directory. Supply all sessions together. |
| [DREAMER](https://zenodo.org/records/546113) | DREAMER.mat with baseline, stimuli, EEG, ECG and ratings. |
| [TUEG](https://isip.piconepress.com/projects/nedc/html/tuh_eeg/index.shtml) | Temple EDF waveform tree with subject_session_trial file stems. Clinical narratives and free-text annotations are excluded. |
| [TUSZ](https://isip.piconepress.com/projects/nedc/html/tuh_eeg/index.shtml) | Temple EDF with matching .csv and/or .csv_bi seizure annotations. Annotation layers remain separate. Earlier LBL/TSE-only distributions need conversion. |

TUEG can contain two session folders with the same subject, session number, run and montage. The first file in sorted path order keeps its original recording identifier. Later files receive `-variant2`, `-variant3` and so on in the recording's `part` field. The loader records the variant number and reason without storing the folder date. Keep the full release tree intact for consistent numbering across repeated imports. If you previously imported the first file, rerun the same upload command with the same release, subject key and policy to add the missing variants.

### Temple SSH downloads for TUEG and TUSZ

Wait for Temple to confirm key activation. Run these commands on the machine that holds your registered identity. Install OpenSSH and rsync on that host. The loaders use `~/.ssh/tuh_eeg_ed25519` by default. To override it, supply `--ssh-key /path/to/private-key` on each command. Keep keys, public certificates, correspondence and access agreements outside the checkout.

Start with the provider's small TEST transfer. Either loader checks the same service. Verify the host fingerprint with Temple before accepting a new host key. The check runs in a temporary directory and does not open MariaDB.

```bash
python load_tusz.py --check-access
```

After a successful check, estimate the space needed. These commands contact Temple and request file lists without transferring signals. Compare the total file size to the space available for datasets. Reserve additional space on the database volume before any import.

```bash
python load_tusz.py --estimate
python load_tueg.py --estimate
df -h datasets
```

Run the downloads separately. Each follows the source links specified in [Temple's download instructions](https://isip.piconepress.com/projects/nedc/html/tuh_eeg/index.shtml). TUEG retrieves EDF files. TUSZ also retrieves CSV and CSV_BI annotations. The filters exclude clinical text reports. Rerun the same command to resume an interrupted transfer. Completed files are reused and partial files are excluded from import.

```bash
python load_tusz.py --download-only
python load_tueg.py --download-only
```

The default destinations are `datasets/TUSZ/v2.0.6/` and `datasets/TUEG/v2.0.2/`. To select a different approved version use `--release vX.Y.Z` consistently for estimation, download and upload. File limits apply only to local reading. Transfers reject `--sample`, `--input-file` and `--limit-files` to prevent unexpected full downloads.

The two download commands never upload data. Review current access grants, permitted users, sidecars, storage and overlap between the two corpora before importing. Use a separate authorized database if existing readers are outside the agreement. Real-file compatibility requires verification against your approved release.

### Partial DEAP mirror

The [Kaggle mirror](https://www.kaggle.com/datasets/harshilgupta28/deap-dataset) lists 12 of 32 participants and an unknown licence. Confirm permission for your intended access and sharing before use. The mirror is opt-in. It has its own subdirectory and release identifier. The normal directory scan excludes that subdirectory. The .dat reader checks the fixed array descriptors, lengths, rating range and trailer. It rejects unfamiliar layouts.

```bash
python load_deap.py --kaggle-subset --download-only
python load_deap.py --kaggle-subset --upload --release kaggle-harshilgupta28-v1-subset --policy /path/to/approved-policy.json
```

This subset can produce 480 trials. Keep it separate from results for the full collection and avoid double counting participants across releases.

### Use policy

Example policy structure. Replace the null fields with documented terms when available. Missing terms do not establish permission.

```json
{
  "access_tier": "restricted",
  "consent_scope": null,
  "dua": null,
  "licence": null,
  "retention": null,
  "deidentification": null
}
```

Store approved policy files outside Git, e.g. ~/.config/brain_db/deap.json. The release labels below are examples. Substitute the actual versions or documented snapshot IDs before the first run.

```bash
(
set -e
policies="$HOME/.config/brain_db"
python load_deap.py    --upload --release deap-mat     --policy "$policies/deap.json"
python load_seed.py    --upload --release seed-original --policy "$policies/seed.json"
python load_dreamer.py --upload --release 1.0.2        --policy "$policies/dreamer.json"
python load_tueg.py    --upload --release v2.0.2 --policy "$policies/tueg.json"
python load_tusz.py    --upload --release v2.0.6 --policy "$policies/tusz.json"
)
```

These five readers have synthetic fixture coverage. Validate the exact file version, units, labels and channel order with an authorized example before large imports. SciPy readers expect standard MAT files. MATLAB v7.3/HDF5 files require a compatible conversion. Large MAT files are decoded in memory one file at a time.

The use policy records terms. Enforcement of purpose, retention, withdrawal and export permissions requires separate access controls. The import log records successful imports. The software does not provide a complete audit of subsequent data access. Treat signals and pseudonymized records as sensitive. Never infer consent, reference, electrode location, demographic information or an observed rest class from missing inputs.

## 7. Verify and resume

Run the following in the MariaDB client with the target database selected. The first query counts imported recordings, distinct participant tokens and native channel values without multiplying counts by the number of events.

```sql
SELECT d.acronym, dr.version, COUNT(DISTINCT r.recording_id) AS recordings,
       COUNT(DISTINCT r.subject_id) AS subject_codes,
       MIN(c.fs_hz) AS min_hz, MAX(c.fs_hz) AS max_hz,
       SUM(c.n_samples) AS channel_values
FROM dataset d JOIN dataset_release dr USING (dataset_id)
JOIN recording r USING (release_id)
JOIN channel c USING (recording_id)
GROUP BY d.acronym, dr.version ORDER BY d.acronym;

SELECT r.recording_id, c.ordinal, c.source_label, c.mapped_label,
       c.channel_type, c.fs_hz, c.unit, c.unit_source, c.unit_confidence,
       c.unit_reference, c.gain, c.n_samples
FROM recording r JOIN channel c USING (recording_id)
WHERE c.mapped_label IN ('C3','Cz','C4')
ORDER BY r.recording_id, c.ordinal LIMIT 30;

SELECT d.acronym, dr.version, a.label, COUNT(*) AS annotations
FROM dataset d JOIN dataset_release dr USING (dataset_id)
JOIN recording r USING (release_id)
JOIN annotation e USING (recording_id)
LEFT JOIN action a USING (action_id)
GROUP BY d.acronym, dr.version, a.label ORDER BY d.acronym, dr.version, a.label;
```

The BCIC IV-1 ASCII archives should give 14 recordings, 59 channels per recording, 1,400 calibration cues and 1,744,202,722 individual channel values. Count real and synthetic cases separately with recording.origin. The seven unannotated evaluation files contribute no class labels. EEGMMI run 04 maps source ordinals 8, 10 and 12 to C3, Cz and C4. BCIC IV-1 uses 26, 28 and 30. Ordinals start at zero.

Each recording is one transaction. Completed recordings stay committed if a later file fails. Rerun the same command after correcting a missing file. Existing complete downloads are reused. Incomplete .partial files are never read as signals. A changed source or policy under an existing identity raises an error. Review the change and use a new release identifier if appropriate. A repeated import with a different subject key will produce different identities. Do not combine partial or repeated runs when reporting clean-load performance.

Recover one calibrated channel in Python from its recording ID and zero-based ordinal. For large recordings iterate over blocks.

```python
import os
from sqlalchemy import create_engine
from brain_import.store import read_channel

engine = create_engine(os.environ["BRAIN_DATABASE_URL"])
with engine.connect() as conn:
    for samples in read_channel(conn, rid=1, ordinal=0, physical=True):
        print(len(samples), samples[:3])
```

The native channel is stored as typed, zlib-compressed binary blocks. Calibrated values equal stored values times gain plus offset. No reader applies a common channel subset. The database does not imply that different montages or tasks are interchangeable.

### Channel unit provenance

| Field | Meaning |
| --- | --- |
| `unit` | Native label after calibration. NULL means unspecified. A marker code can also occupy this field. |
| `unit_source` | Origin of the label, such as `file_header`, `documentation`, `decoder`, `loader` or `unknown`. |
| `unit_confidence` | `verified` for direct evidence, `inferred` for a plausible label, or `unknown` for an unresolved scale. |
| `unit_reference` | File field or reference URL. For unknown units this identifies material consulted, when available. |

Verification concerns the declared scale of the exported values. It does not certify sensor accuracy. BCI IV-3 declares fT in `Info.MEGChannelsSpec`. GDF signals decoded by MNE are in volts. For the DEAP subset, the original manual identifies channel 37 as skin resistance in ohms. The mirrored export lacks calibration metadata, so the label is inferred. BCI IV-4 and DREAMER remain unspecified.

An [OpenBMI collaborator](https://github.com/PatternRecognition/OpenBMI/issues/53#issuecomment-814588946) confirmed µV for task EEG in `x`. The exported values already reflect the 0.1 µV resolution. The loader keeps gain 1. Resting EEG and EMG remain inferred. Rerun the migration above on existing installations to replace the original OpenBMI loader defaults for release 100542 (readers 1.0 and 1.1). Manually reviewed entries are preserved.

Custom readers should supply these attributes on each `Channel`. Missing provenance defaults to unknown. With the Python library, use `unit=None` for native values. An explicit target unit requires verified evidence for every selected channel, including when the requested label matches the native one.

## 8. Generate the performance table

Every successful import writes a JSON report and a channel-mapping CSV under reports/ unless --stats-dir is provided. The JSON includes source and primary file counts, channel ranges, capture rates, durations, annotation counts, decoded values, load time, throughput and database allocation. Acquisition duration sums the longest channel in each imported recording. It may include separately supplied rest windows. Routine loads leave query timings empty.

### Measure signal storage and compression

The loader reports `uncompressed_signal_bytes`, `compressed_signal_bytes`, `compression_ratio` and `storage_savings_pct` for newly committed recordings. A pass that skips every recording reports zero new bytes and null values for the ratio and savings. To measure a whole release, including earlier passes, run [storage.sql](docs/performance/select/storage.sql) on the populated database with a read-only account. It uses the sample count and numeric type of each block to measure the signal bytes before compression, then sums the stored zlib payload lengths. The ratio divides total uncompressed bytes by total compressed bytes, including auxiliary channels. Compare the recording and sample counts with the import inventory.

This query can read the entire signal table. Run it separately from timing tests. The result excludes database indexes, metadata, page overhead and unused space. The DB growth column measures the change in estimated allocation during import. The storage savings percentage uses the signal bytes saved divided by the original signal bytes, multiplied by 100. Both compression metrics exclude DB growth.

### Benchmark SELECTs after the complete import

The [dataset benchmarks](https://makonin.com/brain_db/benchmarks/#dataset-imports) give recording counts, channel ranges, load times, estimated DB growth, signal sizes, compression ratios and storage savings by dataset. The [query measurements](https://makonin.com/brain_db/performance/#query-performance) cover 30 trials of each query on all 6,239 recordings, including DREAMER. The [five-trial preview](https://makonin.com/brain_db/select/preview/) preserves the interim snapshot taken during the OpenBMI import.

Wait for all planned datasets to finish loading. Reconcile counts against the source inventory and import reports using step 7. Create `reports/expected.csv` with the header `dataset,release,recordings` and one row per planned release. For example, the complete EEGMMI release contributes `EEGMMI,1.0.0,1526`. Include every planned collection. Count recordings, since a single MATLAB file can produce multiple recordings.

Use an authorized read-only connection to the populated database. The command compares the complete catalogue to the reviewed CSV before timing any statement. A missing, extra or partial release cancels the benchmark. The check validates counts and versions. It cannot detect a missing file replaced by a different recording with the same count.

```bash
python query_performance.py --expected reports/expected.csv --output reports/select.csv \
    --trials 30 --timings reports/select-trials.csv
```

The four SELECTs retrieve the catalogue, find recordings with at least 64 EEG channels at 128 Hz or higher, group events by action and release, and fetch compressed signal blocks covering the first 32,768 samples of three EEG channels. The signal query uses the first eligible recording by ID. Record the host, software versions, connection type, background load and cache configuration alongside results.

One unreported warm-up precedes each series. The summary CSV reports row counts, compressed payload bytes, minimum, median, nearest-rank 95th percentile and maximum milliseconds. The optional `--timings` file lists the query name, repetition number and elapsed nanoseconds for each measured execution. Choose new output paths for each run. Neither file contains participant identifiers or signals.

Measurements include execution, transfer and fetching all rows through SQLAlchemy. They exclude connection setup, waveform decompression and classifier work. For 30 executions, sort the elapsed times from fastest to slowest. The median averages positions 15 and 16, and the 95th percentile is the value at position 29.

### Reproduce the historical single-file pilot

The optional `--analyze` mode also runs the [pilot query](brain_import/metrics.py) five times on completion. Its single-release timings are separate from the post-import SELECT comparison.

For a clean performance comparison run the following from the repository root as an authorized benchmark administrator on a separate test host with MariaDB socket access. Never grant schema administration privileges to the routine loader. Use previously downloaded source files. The routine below creates six new databases, fails if any already exists and leaves them available for inspection. It assumes the OS account and the administrator's socket login have the same name. Set BRAIN_SUBJECT_KEY as in step 3 first. Adjust the sample paths for a different experiment.

```bash
(
set -e
out="reports/pilot-$(date -u +%Y%m%dT%H%M%SZ)"
for trial in 1 2 3; do
  for name in eegmmi bciciv2b; do
    db="brain_pilot_${name}_${trial}"
    mariadb -e "CREATE DATABASE $db CHARACTER SET utf8mb4"
    mariadb "$db" < brain_db.sql
    export BRAIN_DATABASE_URL="mysql+pymysql://$(id -un)@localhost/$db?unix_socket=/run/mysqld/mysqld.sock"
    src=datasets/EEGMMI/S001/S001R04.edf
    release=1.0.0
    if [ "$name" = bciciv2b ]; then
      src=datasets/BCICIV_2b/B0101T.gdf
      release=original
    fi
    python "load_$name.py" --input-file "$src" --release "$release" --upload --analyze --stats-dir "$out"
  done
done
python performance.py "$out"
cat "$out/performance.csv"
)
```

Use a new report directory and fresh databases for each benchmark. Hold the input manifest, software, hardware, server configuration, cache conditions and background work constant. For full-corpus measurements omit --input-file and confirm the local source inventory first. The tool groups repeated runs, rejects previews, skipped rows and nonempty starting databases, and writes performance.csv and performance.tex. The LaTeX file is a tabular fragment for a two-column figure or table. The [example CSV](docs/performance/pilot/performance.csv) and [example LaTeX](docs/performance/pilot/performance.tex) cover one recording per dataset.

Database size is an estimate of allocated data plus index bytes over all 14 tables from information_schema.TABLES. It includes empty-table overhead and excludes server logs, backups and raw files. The growth field subtracts the pre-import allocation. On a shared schema these metrics reflect the entire schema. --analyze refreshes statistics outside the measured load interval. Load time includes reader startup, source hashing, decoding, compression, inserts and commits. It excludes network download, schema setup, the post-load query and report generation. Concurrent downloads, cache state and storage contention can affect the results.

### Rebuild the charts, report and dataset profiles

To rebuild the [dataset profiles](https://makonin.com/brain_db/benchmarks/#dataset-profiles) and report from the published CSVs, run these commands from the repository root with Times New Roman, XeLaTeX and Poppler installed.

```bash
python docs/performance/select/plot.py docs/performance/select
python docs/performance/select/tables.py
(cd docs/performance/select && xelatex -halt-on-error report.tex)
python docs/performance/select/profiles.py
(cd docs/performance/select/profiles && xelatex -halt-on-error benchmarks.tex)
python docs/performance/select/profiles.py --render
```

For a separate single-file pilot, run `python benchmark_pages.py reports/your-pilot reports/pilot-profiles` and compile the resulting `benchmarks.tex` with XeLaTeX. Unmeasured entries remain blank.

## 9. Maintain the schema and test the readers

```bash
python -m pip install pytest
python -m pytest tests -q
python setup_schema.py > /tmp/brain-schema-review.sql
diff -u brain_db.sql /tmp/brain-schema-review.sql
python draw_schema.py
```

The canonical schema is defined in brain_import/schema.py. draw_schema.py generates the field lists in docs/brain_db_erd.tex using docs/layout.tikz. If the relationships change, update the connector paths in the layout. Compile the standalone source with XeLaTeX, TikZ and Times New Roman. The compiled PDF is included for users without a TeX installation.

For a new dataset add a dedicated top-level reader, preserve native metadata and event codes, document access terms and add a fixture that verifies channel values and annotation boundaries. Never include participant records, credential files or downloaded archives in a commit.

## Build the searchable documentation

Use `python -m pip install -r requirements-docs.txt`, `python build_guide.py` and `mkdocs serve`. Open the local URL printed by MkDocs. The Pages workflow builds only the guide and an explicit set of approved figures. It does not connect to a database. Do not put participant-level examples or login settings in the documentation.

## Licence

The [MIT licence](LICENSE) covers this project's software and original documentation. Each external dataset retains its own licence, citation requirements and access conditions. The software licence grants no rights to recordings.
