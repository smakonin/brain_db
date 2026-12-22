"""Compare brain_db and MOABB on left/right hand imagery in EEGMMI 1.0.0."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import tempfile
from unittest.mock import patch

if __name__ == "__main__":
    for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[key] = "1"

import numpy as np
import sqlalchemy as sa
from scipy.signal import periodogram
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from brain_db import BrainDB
from brain_import.download import PHYSIO, batch, fetch, safe
from brain_import.store import fingerprint

SUBJECTS = list(range(1, 21))
RUNS = [4, 8, 12]
CH = ["C3", "Cz", "C4"]
FS = 160
N = 2 * FS
DB_LABELS = {"MI:left": 0, "MI:right": 1}
MOABB_LABELS = {"left_hand": 0, "right_hand": 1}
REFERENCE = Path(__file__).with_name("results.json")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def filename(subject, run):
    return f"S{subject:03d}/S{subject:03d}R{run:02d}.edf"


def download_subset(root):
    """Fetch only the 60 public EDFs and check them against PhysioNet's manifest."""
    base = f"https://physionet.org/files/{PHYSIO['EEGMMI'][0]}/1.0.0/"
    manifest = root / "SHA256SUMS.txt"
    fetch(base + manifest.name, manifest)
    checks = {}
    for line in manifest.read_text().splitlines():
        if line.strip():
            digest, name = line.split(None, 1)
            checks[name] = digest
    names = [filename(s, r) for s in SUBJECTS for r in RUNS]
    batch((base + name, safe(root, name), checks[name]) for name in names)


def read_pairs(root, engine):
    import mne
    from moabb.datasets import PhysionetMI

    mne.set_log_level("ERROR")
    ds = PhysionetMI(imagined=True, executed=False, subjects=SUBJECTS)
    require(list(ds.hand_runs) == RUNS, "Unexpected imagined hand run definition")
    ds.feet_runs = []

    def edf(subject, run):
        return root / filename(subject, run)

    # Supply local paths instead of downloading. MOABB still reads the EDF,
    # renames channels and interprets annotations independently.
    def paths(subject, runs, **kwargs):
        require(subject in SUBJECTS and all(r in RUNS for r in runs), "Unexpected run")
        return [str(edf(subject, r)) for r in runs]

    with engine.connect() as conn:
        require(conn.exec_driver_sql("SELECT @@session.tx_read_only").scalar() == 1,
                "Expected a read-only MariaDB session")
        rows = conn.execute(sa.text("""
            SELECT r.recording_id, r.source_sha256, r.subject_id, r.run_code
            FROM recording r JOIN dataset_release dr USING (release_id)
            JOIN dataset d USING (dataset_id)
            WHERE d.acronym='EEGMMI' AND dr.version='1.0.0'
              AND r.run_code IN ('04','08','12')
        """)).mappings().all()
    index = {r["source_sha256"]: r for r in rows}
    require(len(index) == len(rows), "Ambiguous source fingerprints")
    db_trials, moabb_trials = {}, {}
    identities, seen = {}, set()
    with BrainDB(engine) as db, patch.object(ds, "_load_data", side_effect=paths):
        for sub in SUBJECTS:
            session = ds.get_data(subjects=[sub])[sub]["0"]
            require(len(session) == len(RUNS), "Missing MOABB run")
            for i, run in enumerate(RUNS):
                path = edf(sub, run)
                row = index.get(fingerprint([path]))
                require(row is not None, f"No matching EEGMMI 1.0.0 import for {path.name}")
                rid = row["recording_id"]
                require(int(row["run_code"]) == run and rid not in seen, "Run mismatch")
                seen.add(rid)
                sid = row["subject_id"]
                require(sid is not None and identities.setdefault(sub, sid) == sid,
                        "Inconsistent database subject grouping")
                before = len(db_trials)
                for ep in db.iter_epochs(ids=[rid], channels=CH, labels=list(DB_LABELS),
                                         tmin=0, tmax=2, fs=FS, unit="uV"):
                    key = (sub, run, round(ep.onset * FS))
                    require(key not in db_trials and ep.subject_id == sid, "Duplicate or wrong subject")
                    db_trials[key] = DB_LABELS[ep.label], ep.window.data
                raw = session[str(i)]
                require(raw.info["sfreq"] == FS, "Unexpected sampling rate")
                require(Path(raw.filenames[0]).resolve() == path.resolve(), "Wrong MOABB run")
                starts = raw.time_as_index(raw.annotations.onset, use_rounding=True)
                for s, label in zip(starts, raw.annotations.description, strict=True):
                    if label == "rest":
                        continue
                    key = (sub, run, int(s))
                    require(key not in moabb_trials, "Duplicate MOABB event")
                    data = raw.get_data(picks=CH, start=int(s), stop=int(s)+N, units="uV")
                    moabb_trials[key] = MOABB_LABELS[label], data
                require(len(db_trials) - before == 15 and db_trials.keys() == moabb_trials.keys(),
                        f"Expected 15 matching imagery cues in {path.name}")
    require(len(set(identities.values())) == len(SUBJECTS), "Subject overlap")
    keys = sorted(db_trials)
    groups = np.array([k[0] for k in keys])
    arrays = {}
    for name, source in [("brain_db", db_trials), ("MOABB", moabb_trials)]:
        y = np.array([source[k][0] for k in keys])
        x = np.stack([source[k][1] for k in keys]).astype(np.float64)
        require(x.shape == (len(keys), len(CH), N) and np.isfinite(x).all(), "Bad epochs")
        arrays[name] = x, y
    require(np.array_equal(arrays["brain_db"][1], arrays["MOABB"][1]), "Label mismatch")
    return arrays, groups, len(seen)


def features(x):
    freqs, power = periodogram(x, fs=FS, window="hann", detrend="constant",
                               scaling="density", axis=-1)
    bands = []
    for lo, hi in [(8, 12), (13, 30)]:
        p = power[..., (freqs >= lo) & (freqs <= hi)].sum(axis=-1) * (freqs[1]-freqs[0])
        bands.append(np.log(np.maximum(p, np.finfo(float).tiny)))
    return np.column_stack(bands)


def metrics(y, pred):
    return dict(correct=int(np.sum(y == pred)), accuracy=float(accuracy_score(y, pred)),
                balanced_accuracy=float(balanced_accuracy_score(y, pred)),
                confusion_matrix=confusion_matrix(y, pred, labels=[0, 1]).tolist())


def evaluate(x, y, groups):
    z = features(x)
    pred = np.full_like(y, -1)
    majority = np.full_like(y, -1)
    folds = []
    for train, test in LeaveOneGroupOut().split(z, y, groups):
        require(not set(groups[train]) & set(groups[test]), "Subject leakage")
        require(len(set(y[test])) == 2 and (pred[test] == -1).all(), "Invalid test fold")
        model = make_pipeline(StandardScaler(),
                              LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto"))
        pred[test] = model.fit(z[train], y[train]).predict(z[test])
        majority[test] = np.bincount(y[train]).argmax()
        folds.append(metrics(y[test], pred[test]))
    require((pred >= 0).all() and len(folds) == len(SUBJECTS), "Missing predictions")
    scores = np.array([f["accuracy"] for f in folds])
    summary = dict(pooled=metrics(y, pred), mean_subject_accuracy=float(scores.mean()),
                   sd_subject_accuracy=float(scores.std(ddof=1)), folds=folds)
    return summary, pred, metrics(y, majority)


def check_reference(result):
    """Check counts exactly while allowing for different floating-point libraries."""
    expected = json.loads(REFERENCE.read_text())
    for key in ("subjects", "runs", "recordings", "channels", "sampling_hz",
                "samples_per_channel", "trials", "class_order", "class_counts",
                "paired_values", "same_predictions", "training_majority"):
        require(result[key] == expected[key], f"Published result differs for {key}")
    for reader in ("brain_db", "MOABB"):
        require(result[reader]["pooled"] == expected[reader]["pooled"],
                f"Published pooled scores differ for {reader}")
    require(result["max_abs_difference_uV"] < 1e-12, "Signals differ by at least 1e-12 µV")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        epilog="Analysis reads MariaDB via BRAIN_DATABASE_URL and local EDF files. "
               "Only --download-only contacts PhysioNet.")
    parser.add_argument("root", nargs="?", type=Path, default=Path("datasets/EEGMMI"),
                        help="EEGMMI directory containing S001 through S020")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--download-only", action="store_true",
                      help="Fetch or verify the 60 EDF files, without opening MariaDB")
    mode.add_argument("--check", action="store_true",
                      help="Check pooled scores, prediction agreement and input measurements")
    parser.add_argument("--out", type=Path, default=Path("reports/eegmmi-classification.json"),
                        help="New JSON file with pooled scores and individual folds")
    args = parser.parse_args()
    if args.download_only:
        download_subset(args.root)
        return
    if not os.environ.get("BRAIN_DATABASE_URL"):
        parser.error("Set BRAIN_DATABASE_URL to an authorized read-only MariaDB connection.")
    if args.out.exists():
        parser.error(f"{args.out} already exists. Use --out with a new filename.")
    for subject in SUBJECTS:
        for run in RUNS:
            if not (args.root / filename(subject, run)).is_file():
                parser.error(f"Missing {filename(subject, run)}. Check the root or use --download-only.")
    try:
        url = sa.engine.make_url(os.environ["BRAIN_DATABASE_URL"])
        if url.get_backend_name() not in ("mysql", "mariadb"):
            parser.error("Use a MariaDB reader connection, for example mysql+pymysql.")
        engine = sa.create_engine(url, hide_parameters=True)
    except (sa.exc.SQLAlchemyError, ValueError, ImportError):
        parser.error("Check BRAIN_DATABASE_URL and the database driver. Use mysql+pymysql.")

    @sa.event.listens_for(engine, "connect")
    def readonly(conn, record):
        with conn.cursor() as cursor:
            cursor.execute("SET SESSION TRANSACTION READ ONLY")

    try:
        with tempfile.TemporaryDirectory() as tmp:
            for key in ("MNE_DATASETS_EEGBCI_PATH", "MNE_DATA", "MPLCONFIGDIR",
                        "XDG_CACHE_HOME", "_MNE_FAKE_HOME_DIR"):
                os.environ[key] = tmp
            os.environ["MOABB_DOWNLOAD_PROVIDER"] = "upstream"
            arrays, groups, nrec = read_pairs(args.root.resolve(), engine)
    except sa.exc.SQLAlchemyError:
        parser.error("Check MariaDB connectivity, reader permissions and the brain_db schema.")
    finally:
        engine.dispose()

    x, y = arrays["brain_db"]
    versions = {p: version(p) for p in ("brain-db", "moabb", "mne", "numpy", "scipy",
                                        "scikit-learn", "SQLAlchemy", "PyMySQL")}
    result = dict(python=platform.python_version(), versions=versions, subjects=len(SUBJECTS),
                  runs=RUNS, recordings=nrec, channels=CH, sampling_hz=FS,
                  samples_per_channel=N, trials=len(y), class_order=["left", "right"],
                  class_counts=np.bincount(y).tolist(), paired_values=x.size,
                  max_abs_difference_uV=float(np.max(np.abs(x-arrays["MOABB"][0]))))
    predictions = {}
    for name, (signals, labels) in arrays.items():
        result[name], predictions[name], baseline = evaluate(signals, labels, groups)
    result["training_majority"] = baseline
    result["same_predictions"] = int(np.sum(predictions["brain_db"] == predictions["MOABB"]))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as output:
        output.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    for name in arrays:
        del result[name]["folds"]
    print(json.dumps(result, indent=2))
    if args.check:
        try:
            check_reference(result)
        except ValueError as error:
            parser.error(f"{error}. Inspect the measurements in {args.out}")
        print("Matched the published counts, pooled scores and prediction agreement. "
              "Maximum absolute signal difference below 1e-12 µV.")


if __name__ == "__main__":
    main()
