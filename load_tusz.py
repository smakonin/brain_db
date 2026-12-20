import csv
import re

from brain_import import tuh_download
from brain_import.cli import main
from brain_import.model import Event
from brain_import.temple import temple


def read(path):
    sidecars = [
        f
        for f in (path.with_suffix(".csv"), path.with_suffix(".csv_bi"))
        if f.is_file()
    ]
    if not sidecars:
        raise ValueError("TUSZ requires the matching CSV or CSV_BI annotations")
    for rec in temple(path):
        rec.companions = tuple(sidecars)
        for file in sidecars:
            with file.open(encoding="utf-8-sig") as src:
                rows = csv.DictReader(
                    line
                    for line in src
                    if line.strip() and not line.lstrip().startswith("#")
                )
                for row in rows:
                    a, b = float(row["start_time"]), float(row["stop_time"])
                    code = row["label"].strip()
                    if not re.fullmatch("[a-zA-Z0-9_]+", code):
                        raise ValueError("Unexpected label")
                    rec.events.append(
                        Event(
                            a,
                            code,
                            code,
                            b - a,
                            {
                                "channel": row["channel"],
                                "layer": file.suffix,
                                "confidence": float(row["confidence"]),
                            },
                        )
                    )
        yield rec


if __name__ == "__main__":
    main("TUSZ", r"\w+_s\d+_t\d+\.edf", read, remote=tuh_download)
