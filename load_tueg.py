from brain_import import tuh_download
from brain_import.cli import main
from brain_import.temple import temple


def read(path):
    yield from temple(path)


if __name__ == "__main__":
    main("TUEG", r"\w+_s\d+_t\d+\.edf", read, remote=tuh_download)
