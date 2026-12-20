"""DEAP preprocessed MATLAB distribution only. Avoid untrusted pickle files."""

from scipy.io import loadmat

from brain_import.cli import main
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


def read(path):
    d = loadmat(path)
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
    main("DEAP", r"s\d{2}\.mat", read)
