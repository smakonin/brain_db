"""Download only public datasets. Restricted datasets require authorized local files."""

import hashlib
import os
import shutil
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BCI = {
    "BCICIV_1": ["1calib_1000Hz_asc", "1eval_1000Hz_asc"],
    "BCICIV_2a": ["2a_gdf"],
    "BCICIV_2b": ["2b_gdf"],
    "BCICIV_3": ["3_mat"],
    "BCICIV_4": ["4_mat"],
}
PHYSIO = {
    "EEGMMI": ("eegmmidb", ["S001/S001R04.edf"]),
    "CHB-MIT": ("chbmit", ["chb01/chb01_03.edf", "chb01/chb01-summary.txt"]),
    "Sleep-EDF": (
        "sleep-edfx",
        ["sleep-cassette/SC4001EC-Hypnogram.edf", "sleep-cassette/SC4001E0-PSG.edf"],
    ),
}
TUH = "https://isip.piconepress.com/projects/nedc/html/tuh_eeg/index.shtml"
ACCESS = {
    "DEAP": "https://research.utwente.nl/en/publications/deap-a-database-for-emotion-analysis-using-physiological-signals/",
    "DREAMER": "https://zenodo.org/records/546113",
    "SEED": "https://bcmi.sjtu.edu.cn/home/seed/downloads.html",
    "TUEG": TUH,
    "TUSZ": TUH,
}


def safe(root, name):
    target = (root / name).resolve()
    if (
        not target.is_relative_to(root.resolve())
        or ".." in Path(name).parts
        or Path(name).is_absolute()
    ):
        raise ValueError("Unsafe download path")
    return target


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(url, path, checksum=None):
    for retry in range(5):
        try:
            return transfer(url, path, checksum)
        except (OSError, ValueError) as exc:
            if retry == 4 or path.exists():
                raise
            print(f"Retry {path.name}: {type(exc).__name__}", flush=True)
            time.sleep(3 * 2**retry)


def batch(items):
    workers = max(1, min(5, int(os.environ.get("BRAIN_DOWNLOAD_WORKERS", "1"))))
    failed = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        tasks = [(pool.submit(fetch, *item), item[1]) for item in items]
        for task, path in tasks:
            try:
                task.result()
            except Exception as exc:
                print(f"Failed {path.name}: {exc}", flush=True)
                failed.append(path)
    if failed:
        raise RuntimeError(f"{len(failed)} files failed. Run again to retry.")
    print(f"Complete: {len(tasks)} files", flush=True)


def transfer(url, path, checksum=None):
    if path.exists():
        if checksum and sha(path) != checksum:
            raise ValueError("Local file differs from source checksum")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".partial")
    print("Fetching", path.name, flush=True)
    with urllib.request.urlopen(url, timeout=180) as response, part.open("wb") as f:
        if response.headers.get_content_type() == "text/html":
            raise ValueError("Download returned HTML")
        shutil.copyfileobj(response, f, 1024 * 1024)
        size = response.headers.get("Content-Length")
        if not f.tell() or (size and f.tell() != int(size)):
            raise ValueError("Incomplete response")
    if checksum and sha(part) != checksum:
        raise ValueError("Checksum mismatch")
    part.replace(path)


def extract(path, root):
    with zipfile.ZipFile(path) as archive:
        for item in archive.infolist():
            if item.is_dir():
                continue
            target = safe(root, item.filename)
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                if target.stat().st_size != item.file_size:
                    raise ValueError("Existing extracted file has a different size")
                continue
            part = target.with_name(target.name + ".partial")
            with archive.open(item) as src, part.open("wb") as dest:
                shutil.copyfileobj(src, dest, 1024 * 1024)
            part.replace(target)


def download(dataset, root, sample=False):
    if dataset in ACCESS:
        raise SystemExit(
            f"Access approval required at {ACCESS[dataset]}. Place authorized files in {root} and omit --download."
        )
    root.mkdir(parents=True, exist_ok=True)
    if dataset in BCI:
        for suffix in BCI[dataset][: 1 if sample else None]:
            name = "BCICIV_" + suffix + ".zip"
            fetch(
                "https://www.bbci.de/competition/download/competition_iv/" + name,
                root / name,
            )
            extract(root / name, root)
    elif dataset in PHYSIO:
        corpus, example = PHYSIO[dataset]
        base = f"https://physionet.org/files/{corpus}/1.0.0/"
        manifest = root / "SHA256SUMS.txt"
        fetch(base + manifest.name, manifest)
        checks = {
            name: digest
            for digest, name in (
                line.split(None, 1)
                for line in manifest.read_text().splitlines()
                if line
            )
        }
        batch(
            (base + urllib.request.quote(name), safe(root, name), checks[name])
            for name in (example if sample else sorted(checks))
        )
    elif dataset == "HGD":
        base = (
            "https://web.gin.g-node.org/robintibor/high-gamma-dataset/raw/master/data/"
        )
        items = []
        for split in ("train", "test"):
            for i in range(1, 15):
                name = f"{split}/{i}.edf"
                items.append((base + name, root / name))
        batch(items[:1] if sample else items)
    elif dataset == "OpenBMI":
        base = "https://s3.ap-northeast-1.wasabisys.com/gigadb-datasets/live/pub/10.5524/100001_101000/100542/"
        items = []
        for session in (1, 2):
            for subject in range(1, 55):
                for task in ["MI", "ERP", "SSVEP"]:
                    name = f"session{session}/s{subject}/sess{session:02}_subj{subject:02}_EEG_{task}.mat"
                    items.append((base + name, root / name))
        batch(items[:1] if sample else items)
    else:
        raise ValueError("Unknown dataset")
