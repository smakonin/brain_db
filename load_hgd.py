from brain_import.cli import main
from brain_import.edf import edf


def read(path):
    split = path.parent.name
    if split not in ("train", "test"):
        raise ValueError("Preserve the HGD train/test folders")
    for rec in edf(path, path.stem, split, partition=split):
        for ch in rec.channels:
            ch.mapped = ch.name.removeprefix("EEG ")
        for e in rec.events:
            e.label = {
                "right_hand": "execution:right",
                "left_hand": "execution:left",
                "feet": "execution:feet",
                "rest": "rest",
            }.get(e.code)
        yield rec


if __name__ == "__main__":
    main("HGD", r"\d+\.edf", read)
