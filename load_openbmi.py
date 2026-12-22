import numpy as np
from scipy.io import loadmat

from brain_import.cli import main
from brain_import.units import with_units
from brain_import.model import Event, Recording, matrix, named


@with_units("OpenBMI")
def read(path):
    session, subject, _, task = path.stem.split("_")
    d = loadmat(path, simplify_cells=True)
    for split in ("train", "test"):
        v = d[f"EEG_{task}_{split}"]
        hz = float(v["fs"])
        channels = named(np.atleast_1d(v["chan"]), "EEG", hz, "uV")
        x = matrix(v["x"], len(channels))
        part = f"{session}-{task}-{split}"
        chunks = [(0, x)]
        combined = channels.copy()
        if "EMG" in v and np.size(v["EMG"]):
            emg = np.asarray(v["EMG"])
            if len(emg) != len(x):
                raise ValueError("EMG and EEG sample counts differ")
            chunks.append((len(channels), emg))
            combined += named(np.atleast_1d(v["EMG_index"]), "EMG", hz, "uV")
            matrix(emg, len(combined) - len(channels))
        labels = {int(i): str(s) for i, s in v["class"]}
        events = []
        for t, y in zip(np.atleast_1d(v["t"]), np.atleast_1d(v["y_dec"]), strict=True):
            events.append(
                Event(
                    (int(t) - 1) / hz,
                    str(y),
                    task + ":" + labels[int(y)],
                    details={"source_sample_1based": int(t)},
                )
            )
        yield Recording(
            subject,
            part,
            combined,
            chunks,
            events,
            partition=split,
            session=session,
            reference="nasion",
            details={"task": task},
        )
        for rest in ("pre_rest", "post_rest"):
            if rest in v and np.size(v[rest]):
                r = matrix(v[rest], len(channels))
                yield Recording(
                    subject,
                    part + "-" + rest,
                    channels,
                    [(0, r)],
                    [Event(0, rest, "rest", len(r) / hz)],
                    partition=split,
                    session=session,
                    reference="nasion",
                )


if __name__ == "__main__":
    main("OpenBMI", r"sess\d+_subj\d+_EEG_(?:MI|ERP|SSVEP)\.mat", read)
