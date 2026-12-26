"""Run BrainDB queries from a Mac or Linux workstation over SSH."""

import argparse
from contextlib import contextmanager
from getpass import getpass
from itertools import islice
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from sqlalchemy import URL
from sqlalchemy.exc import DBAPIError

from brain_db import BrainDB, Epochs

HOST = "ensc-mcl-39.engineering.sfu.ca"
CHANNELS = ["C3", "Cz", "C4"]


@contextmanager
def tunnel(ssh_user, *, db_password=False):
    """Create a private local socket forwarded to MariaDB on the SFU host."""
    with TemporaryDirectory(dir="/tmp") as folder:
        path = Path(folder) / "db.sock"
        target = "127.0.0.1:3306" if db_password else "/run/mysqld/mysqld.sock"
        command = [
            "ssh", "-NT", "-S", "none", "-o", "ExitOnForwardFailure=yes",
            "-o", "ConnectTimeout=15", "-L", f"{path}:{target}",
            "-l", ssh_user, HOST,
        ]
        with subprocess.Popen(command) as ssh:
            try:
                deadline = time.monotonic() + 120
                while not path.is_socket():
                    if ssh.poll() is not None:
                        raise ConnectionError("SSH failed. Check the SFU VPN and your SSH login.")
                    if time.monotonic() >= deadline:
                        raise TimeoutError("SSH login timed out.")
                    time.sleep(0.1)
                yield str(path)
            finally:
                ssh.terminate()
                try:
                    ssh.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    ssh.kill()


@contextmanager
def connect(*, db_password=False):
    """Use the SSH identity for MariaDB, or request a separate TCP login."""
    ssh_user = input(f"SSH username on {HOST}: ").strip()
    if not ssh_user:
        raise ValueError("Enter your SSH username.")
    with tunnel(ssh_user, db_password=db_password) as path:
        reader, password = ssh_user, None
        if db_password:
            reader = input("MariaDB username: ").strip()
            if not reader:
                raise ValueError("Enter your MariaDB username.")
            password = getpass("MariaDB password: ")
        url = URL.create(
            "mysql+pymysql", username=reader, password=password,
            database="brain_db", query={"unix_socket": path, "connect_timeout": "15"},
        )
        with BrainDB(url) as db:
            yield db


def first_window(db):
    runs = db.recordings(datasets="EEGMMI", runs="04", origins="human")
    if not runs:
        raise LookupError("No accessible human EEGMMI run 04.")
    return db.window(runs[0]["recording_id"], channels=CHANNELS,
                     start=0, stop=2, fs=128, unit="uV")


def mixed_epochs(db):
    """Take two imagery cues per dataset, keeping labels and provenance."""
    rows = []
    for name, filters in [("EEGMMI", {"runs": "04"}), ("BCICIV_1", {"partitions": "calib"})]:
        epochs = db.iter_epochs(
            datasets=name, channels=CHANNELS, labels=["MI:left", "MI:right"],
            tmin=0.5, tmax=2.5, fs=128, unit="uV", **filters,
        )
        pair = list(islice(epochs, 2))
        if len(pair) != 2:
            raise LookupError(f"Need two accessible motor imagery cues in {name}.")
        rows.extend(pair)
    return Epochs(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mix", action="store_true", help="Also combine EEGMMI and BCICIV_1")
    parser.add_argument("--db-password", action="store_true",
                        help="Use a separate MariaDB login over TCP instead of Unix socket authentication")
    args = parser.parse_args()
    with connect(db_password=args.db_password) as db:
        print(db.datasets())
        window = first_window(db)
        print("EEGMMI run 04, C3/Cz/C4, 128 Hz, µV:", window.data.shape)
        if args.mix:
            data = mixed_epochs(db)
            print("Mixed epochs:", data.X.shape)
            for row in data.rows:
                print(row.dataset, row.label, row.onset)


if __name__ == "__main__":
    try:
        main()
    except DBAPIError as exc:
        code = exc.orig.args[0] if exc.orig.args else None
        if code in (1044, 1045, 1142, 1698):
            raise SystemExit("Check your MariaDB login and read permissions for brain_db.") from None
        raise SystemExit(f"MariaDB error {code}. Check SSH forwarding and database access.") from None
    except (OSError, LookupError, ValueError) as exc:
        raise SystemExit(str(exc)) from None
