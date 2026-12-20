from brain_import.cli import main
from brain_import.graz import read_gdf


def read(path):
    yield from read_gdf(path, ["C3", "Cz", "C4"], "bipolar")


if __name__ == "__main__":
    main("BCICIV_2b", r"B\d{4}[TE]\.gdf", read)
