"""SEED original preprocessed trials, not extracted features or SEED-IV."""

import re

import numpy as np
from scipy.io import loadmat

from brain_import.cli import main
from brain_import.units import with_units
from brain_import.model import Event, Recording, matrix, named

ORDER = """Fp1 Fpz Fp2 AF3 AF4 F7 F5 F3 F1 Fz F2 F4 F6 F8 FT7 FC5 FC3 FC1 FCz FC2 FC4 FC6 FT8
T7 C5 C3 C1 Cz C2 C4 C6 T8 TP7 CP5 CP3 CP1 CPz CP2 CP4 CP6 TP8 P7 P5 P3 P1 Pz P2 P4 P6 P8
PO7 PO5 PO3 POz PO4 PO6 PO8 CB1 O1 Oz O2 CB2"""


@with_units("SEED")
def read(path):
    subject = path.stem.split("_")[0]
    label_file = path.with_name("label.mat")
    labels = np.ravel(loadmat(label_file)["label"])
    session = str(sorted(path.parent.glob(subject + "_*.mat")).index(path) + 1)
    d = loadmat(path)
    trials = {
        int(m[1]): v
        for k, v in d.items()
        if (m := re.fullmatch(r".*_eeg(\d+)", k, re.IGNORECASE))
    }
    if set(trials) != set(range(1, len(labels) + 1)):
        raise ValueError("Trial keys and labels disagree")
    for i, y in enumerate(labels, 1):
        x = matrix(trials[i].T, 62)
        mood = {-1: "negative", 0: "neutral", 1: "positive"}[int(y)]
        yield Recording(
            subject,
            f"{session}-{i}",
            named(ORDER.split(), "EEG", 200),
            [(0, x)],
            [Event(0, str(int(y)), mood, len(x) / 200)],
            session=session,
            companions=(label_file,),
        )


if __name__ == "__main__":
    main("SEED", r"\d+_\d{8}\.mat", read)
