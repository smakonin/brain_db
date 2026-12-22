# MOABB classification

[Results table](https://makonin.com/brain_db/performance/#moabb-classification) · [Python script](compare_readers.py) · [Requirements](requirements.txt) · [Aggregate results](results.json)

We tested whether the choice of EEG reader changed the predicted hand in a motor imagery task. On SFU, both classifiers made the same prediction on all 900 trials. Each classified 522 correctly (58.00% accuracy, 57.99% balanced accuracy). Always predicting the most frequent class in the training set gave 50.56% accuracy.

## How we compared the readers

We used [EEGMMI 1.0.0](https://physionet.org/content/eegmmidb/1.0.0/), participants S001–S020, runs 04, 08 and 12. Each of the 60 recordings contains 15 cues for imagined left or right fist movement.

1. **Read each trial twice.** The brain_db Python client retrieved epochs from MariaDB. MOABB 1.7.2 used its PhysionetMI reader on the original EDF+ files. The script supplies local paths in place of MOABB’s download step. Each reader decodes its own signals and labels. The script checks file fingerprints, participant grouping, runs, cue onsets and labels before training.
2. **Extract six features.** For each cue, take the first two seconds from C3, Cz and C4 at 160 Hz. Subtract each channel’s epoch mean and compute a Hann periodogram. Sum the spectral densities in 8–12 Hz and 13–30 Hz, including both endpoints, multiply by the 0.5 Hz bin width and take the natural logarithm of each band power.
3. **Hold out each participant once.** For each reader and each fold, fit a standard scaler and a linear discriminant classifier with automatic covariance shrinkage on 19 participants. Predict all 45 trials of the remaining participant. The majority baseline uses the training labels in that fold.

The comparison covers one task, channel selection and analysis window. It measures prediction agreement. Database query timings come from a separate experiment.

## Reproduce the classification

Run these commands from the root of a [brain_db checkout](https://github.com/smakonin/brain_db) on Linux or macOS. The SFU run used Python 3.12.3 and [brain_db 0.2.0](https://github.com/smakonin/brain_db/commit/649920cf1df80dd706b2b83a63ce5586809b4be8). The comparison dependencies are separate from the standard library installation.

```bash
python3.12 -m venv .venv-moabb
source .venv-moabb/bin/activate
python -m pip install . -r docs/performance/classification/requirements.txt
python docs/performance/classification/compare_readers.py --download-only
```

The last command fetches the 60 public EDF files into `datasets/EEGMMI/` and checks them against PhysioNet’s SHA256SUMS.txt. It reuses matching files and needs no database access. Keep the EDFs after import so MOABB can read them independently.

**If the recordings are missing from MariaDB**, follow the [server and loader setup](https://makonin.com/brain_db/server/) to configure the schema, loader connection and stable subject key. As the authorized loader, run the command below once. It imports **all** matching files under the selected directory. Use a separate empty directory for the 60-file download if you want to limit a new import to those files.

```bash
python load_eegmmi.py --data-dir datasets/EEGMMI --upload --release 1.0.0
```

**Run the comparison** with [read-only access](https://makonin.com/brain_db/search/#connect-with-a-read-only-account). Set `BRAIN_DATABASE_URL` to the approved MariaDB reader connection in your shell. The comparison does not need the loader’s subject key.

```bash
python docs/performance/classification/compare_readers.py datasets/EEGMMI --check
```

The script writes `reports/eegmmi-classification.json` with software versions, per-fold scores and pooled confusion matrices. Rows represent actual classes and columns represent predictions, both in left, right order. Use `--out reports/rerun.json` for a subsequent run. Existing results are never overwritten.

With `--check`, the script exits with an error if the input counts, pooled scores, confusion matrices or number of matching predictions differ from the published results, or if any signal pair differs by at least 10⁻¹² µV. For a different data directory, pass the same path to the download, loader and comparison commands.
