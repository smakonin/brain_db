from brain_import.cli import main
from brain_import.graz import read_gdf


def read(path):
    order = (
        "Fz FC3 FC1 FCz FC2 FC4 C5 C3 C1 Cz C2 C4 C6 CP3 CP1 CPz CP2 CP4 P1 Pz P2 POz"
    )
    yield from read_gdf(path, order.split(), "left mastoid")


if __name__ == "__main__":
    main("BCICIV_2a", r"A\d{2}[TE]\.gdf", read)
