import numpy as np
from scipy.io import loadmat

from brain_import.cli import main
from brain_import.units import with_units
from brain_import.model import Event, Recording, matrix, named


@with_units("DREAMER")
def read(path):
    d = loadmat(path, simplify_cells=True)["DREAMER"]
    eeg = named(
        ["AF3", "F7", "F3", "FC5", "T7", "P7", "O1", "O2", "P8", "T8", "FC6", "F4", "F8", "AF4"],
        "EEG",
        d["EEG_SamplingRate"],
    )
    ecg = named(["ECG1", "ECG2"], "ECG", d["ECG_SamplingRate"])
    for s, v in enumerate(np.atleast_1d(d["Data"]), 1):
        for phase in ["baseline", "stimuli"]:
            pairs = zip(v["EEG"][phase], v["ECG"][phase], strict=True)
            for i, (x, y) in enumerate(pairs):
                scores = {}
                if phase == "stimuli":
                    for k in ("Valence", "Arousal", "Dominance"):
                        scores[k.lower()] = float(np.ravel(v["Score" + k])[i])
                yield Recording(
                    str(s),
                    f"{phase}-{i + 1}",
                    eeg + ecg,
                    [(0, matrix(x, 14)), (14, matrix(y, 2))],
                    [Event(0, phase, phase, len(x) / eeg[0].hz, scores)],
                )


if __name__ == "__main__":
    main("DREAMER", r"DREAMER\.mat", read)
