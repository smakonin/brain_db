from scipy.io import loadmat

from brain_import.cli import main
from brain_import.units import with_units
from brain_import.model import Event, Recording, matrix, named


@with_units("BCICIV_3")
def read(path):
    d = loadmat(path, simplify_cells=True)
    info = d["Info"]
    hz = float(info["SampleRate"])
    unit = "fT" if "(unit: fT)" in str(info.get("MEGChannelsSpec", "")) else None
    channels = named(info["MEGChannelPosition"], "MEG", hz, unit)
    groups = list(d["training_data"]) + [d["test_data"]]
    for idx, group in enumerate(groups):
        train = idx < len(groups) - 1
        split = "train" if train else "test"
        label = str(info["ClassLabelForTrainingData"][idx]) if train else None
        for j, trial in enumerate(group):
            x = matrix(trial, len(channels))
            yield Recording(
                path.stem,
                f"{split}-{idx + 1}-{j + 1}",
                channels,
                [(0, x)],
                [Event(0, str(idx + 1) if train else "unknown", label, len(x) / hz)],
                partition=split,
                filters=info["Filter"],
                details={"source_time_seconds": info["TimeInSec"].tolist()},
            )


if __name__ == "__main__":
    main("BCICIV_3", r"S[12]\.mat", read)
