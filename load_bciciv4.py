from scipy.io import loadmat

from brain_import.cli import main
from brain_import.units import with_units
from brain_import.model import Recording, matrix, named


@with_units("BCICIV_4")
def read(path):
    d = loadmat(path)
    for part in ["train", "test"]:
        x = d[part + "_data"]
        width = x.shape[1]
        channels = named([f"ECoG{i + 1}" for i in range(width)], "ECOG", 1000)
        chunks = [(0, x)]
        if part == "train":
            glove = matrix(d["train_dg"], 5)
            if len(glove) != len(x):
                raise ValueError("ECoG and glove lengths differ")
            channels += named(["thumb", "index", "middle", "ring", "little"], "FLEXION", 1000)
            chunks.append((width, glove))
        yield Recording(
            path.stem.split("_")[0],
            part,
            channels,
            chunks,
            partition=part,
            filters="0.15-200 Hz",
            details={"contact_order": "scrambled", "labels": "ordinal"},
        )


if __name__ == "__main__":
    main("BCICIV_4", r"sub[123]_comp\.mat", read)
