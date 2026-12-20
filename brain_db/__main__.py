"""Try brain_db offline or inspect a configured database."""

import argparse
from importlib.metadata import PackageNotFoundError, version
import os

from sqlalchemy.exc import SQLAlchemyError

from .client import BrainDB


def main(argv=None):
    try:
        release = version("brain-db")
    except PackageNotFoundError:
        release = "source checkout"
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Installation and examples: https://makonin.com/brain_db/install/",
    )
    parser.add_argument("--version", action="version", version=f"brain-db {release}")
    commands = parser.add_subparsers(dest="command", title="commands")
    commands.add_parser("demo", help="read synthetic EEG in memory, without a server")
    commands.add_parser("datasets", help="list releases using BRAIN_DATABASE_URL")
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return
    if args.command == "demo":
        with BrainDB.demo() as db:
            data = db.epochs(
                datasets="DEMO", origins="synthetic", channels=["C3", "Cz", "C4"],
                labels=["left", "right"], tmin=0, tmax=2, fs=128, unit="uV",
            )
            print("Synthetic EEG in memory, 128 Hz, C3 / Cz / C4")
            print("Epochs × channels × samples:", data.X.shape)
            print("Labels:", ", ".join(data.y))
        return
    if not os.environ.get("BRAIN_DATABASE_URL"):
        parser.error("Set BRAIN_DATABASE_URL for read access or run the demo command.")
    try:
        with BrainDB() as db:
            rows = db.datasets()
    except (SQLAlchemyError, ValueError, ImportError):
        parser.error("Cannot read the catalogue. Check the URL, driver, schema and read permissions.")
    if not rows:
        print("No recordings found.")
        return
    print("Dataset\tRelease\tSubjects\tRecordings")
    for r in rows:
        print(r["acronym"], r["version"], r["subjects"], r["recordings"], sep="\t")


if __name__ == "__main__":
    main()
