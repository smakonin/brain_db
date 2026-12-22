"""Read DEAP MATLAB files or the verified fixed-layout Python distribution."""

import zipfile

import numpy as np
from scipy.io import loadmat

from brain_import.cli import main
from brain_import.download import extract, fetch
from brain_import.units import with_units
from brain_import.model import Channel, Event, Recording, matrix, named

EEG = "Fp1 AF3 F3 F7 FC5 FC1 C3 T7 CP5 CP1 P3 P7 PO3 O1 Oz Pz Fp2 AF4 Fz F4 F8 FC6 FC2 Cz C4 T8 CP6 CP2 P4 P8 PO4 O2"
AUX = [
    ("hEOG", "EOG"),
    ("vEOG", "EOG"),
    ("zygomaticus", "EMG"),
    ("trapezius", "EMG"),
    ("GSR", "GSR"),
    ("respiration", "RESP"),
    ("plethysmograph", "PPG"),
    ("temperature", "TEMP"),
]


# Exact numeric array descriptors in the Python 2 distribution. Compare bytes
# and read fixed-size arrays only. Never invoke a pickle deserializer.
LABEL_HEADER = (
    b"}q\x01(U\x06labelsq\x02cnumpy.core.multiarray\n_reconstruct\nq\x03(cnumpy\n"
    b"ndarray\nq\x04(K\x00tU\x01btRq\x05(K\x01(K(K\x04tcnumpy\ndtype\nq\x06"
    b"(U\x02f8K\x00K\x01tRq\x07(K\x03U\x01<NNNJ\xff\xff\xff\xffJ\xff\xff\xff\xffK\x00"
    b"tbI01\nT\x00\x05\x00\x00"
)
DATA_HEADER = (
    b"tbU\x04dataq\x08h\x03(h\x04(K\x00tU\x01btRq\t(K\x01(K(K(M\x80\x1fth\x07"
    b"I00\nT\x00\x00\x27\x06"
)


def download_subset(root):
    """Download the explicitly selected 12-subject mirror, checking its inventory."""
    path = root / "deap-dataset-v1.zip"
    fetch("https://www.kaggle.com/api/v1/datasets/download/harshilgupta28/deap-dataset", path)
    expected = {f"s{i:02d}.dat" for i in (1, 2, 3, 5, 7, 8, 9, 11, 15, 16, 22, 25)}
    with zipfile.ZipFile(path) as archive:
        if (len(archive.namelist()) != len(expected) or set(archive.namelist()) != expected
                or any(i.file_size != 103220683 for i in archive.infolist())):
            raise ValueError("DEAP archive inventory differs from the 12-file mirror")
    extract(path, root)


def read_dat(path):
    """Decode only the known two-array layout, with no executable objects."""
    with path.open("rb") as f:
        if path.stat().st_size != 103220683 or f.read(len(LABEL_HEADER)) != LABEL_HEADER:
            raise ValueError("Unsupported DEAP .dat size or rating descriptor")
        labels = np.fromfile(f, dtype="<f8", count=160).reshape(40, 4, order="F")
        if not np.isfinite(labels).all() or labels.min() < 1 or labels.max() > 9:
            raise ValueError("DEAP ratings outside [1, 9]")
        if f.read(len(DATA_HEADER)) != DATA_HEADER:
            raise ValueError("Unsupported DEAP signal descriptor")
        data = np.fromfile(f, dtype="<f8", count=40 * 40 * 8064).reshape(40, 40, 8064)
        if f.read(5) != b"tbu.":
            raise ValueError("Unexpected DEAP trailer")
    return {"data": data, "labels": labels}


@with_units("DEAP")
def read(path):
    d = read_dat(path) if path.suffix.lower() == ".dat" else loadmat(path)
    channels = named(EEG.split(), "EEG", 128) + [Channel(a, b, 128) for a, b in AUX]
    for i, (trial, ratings) in enumerate(zip(d["data"], d["labels"], strict=True), 1):
        x = matrix(trial.T, 40)
        if len(x) <= 384:
            raise ValueError("Missing DEAP stimulus")
        scores = dict(
            zip(
                ["valence", "arousal", "dominance", "liking"],
                map(float, ratings),
                strict=True,
            )
        )
        yield Recording(
            path.stem,
            f"trial-{i}",
            channels,
            [(0, x)],
            [Event(3, "stimulus", "video", (len(x) - 384) / 128, scores)],
            reference="common average EEG",
            filters="preprocessed EEG 4-45 Hz",
        )


if __name__ == "__main__":
    main("DEAP", r"s\d{2}\.(?:mat|dat)", read, subset_download=download_subset)
