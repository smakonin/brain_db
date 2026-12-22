"""BCI Competition IV-1 ASCII, including all 59 channels."""

from itertools import islice

import numpy as np

from brain_import.cli import main
from brain_import.units import with_units
from brain_import.model import Channel, Event, Recording


def chunks(path, width):
    with path.open("rb") as stream:
        while lines := list(islice(stream, 16384)):
            x = np.loadtxt(lines, dtype=np.int64, ndmin=2, comments=None)
            if (
                len(x) != len(lines)
                or x.shape[1] != width
                or x.min() < -32768
                or x.max() > 32767
            ):
                raise ValueError("Invalid ASCII row width or integer range")
            yield 0, x.astype("<i2")


@with_units("BCICIV_1")
def read(path):
    _, split, code, rate, _ = path.stem.split("_")
    subject = code[-1].lower()
    header = path.with_name(path.name.replace("_cnt.", "_nfo."))
    info = dict(
        line.split(": ", 1) for line in header.read_text().splitlines() if ": " in line
    )
    hz = int(info["fs"])
    labels = info["clab"].split(", ")
    classes = info["classes"].split(", ")
    if len(labels) != 59 or len(set(labels)) != 59 or len(classes) != 2:
        raise ValueError("Unexpected IV-1 header")
    channels = [Channel(n, "EEG", hz, "uV", 0.1) for n in labels]
    if "xpos" in info and "ypos" in info:
        x, y = [[float(v) for v in info[k].split(",")] for k in ("xpos", "ypos")]
        for ch, a, b in zip(channels, x, y, strict=True):
            ch.details.update(
                projection_xy=[a, b],
                position_status="suspect" if x == y else "source_2d",
            )
    events, companions = [], [header]
    if split == "calib":
        markers = path.with_name(path.name.replace("_cnt.", "_mrk."))
        companions.append(markers)
        for line in markers.read_text().splitlines():
            pos, cls = map(float, line.split())
            if not pos.is_integer() or cls not in (-1, 1):
                raise ValueError("Invalid cue")
            events.append(
                Event(
                    (pos - 1) / hz,
                    str(int(cls)),
                    "MI:" + classes[int(cls == 1)],
                    4,
                    {"source_sample_1based": int(pos)},
                )
            )
    yield Recording(
        subject,
        split + "-" + rate,
        channels,
        chunks(path, len(channels)),
        events,
        partition=split,
        origin="synthetic" if subject in "cde" else "human",
        filters="0.05-200 Hz" if hz == 1000 else None,
        companions=tuple(companions),
    )


if __name__ == "__main__":
    main("BCICIV_1", r"BCICIV_(?:calib|eval)_ds1[a-g]_\d+Hz_cnt\.txt", read)
