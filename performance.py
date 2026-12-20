"""Build comparable CSV and LaTeX rows from isolated, fresh loader runs."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import median


def summarize(folder):
    grouped = defaultdict(list)
    for path in sorted(folder.glob("*.json")):
        r = json.loads(path.read_text())
        if (
            r["mode"] != "upload"
            or r["initial_recordings"]
            or r["skipped"]
            or not r["recordings"]
            or not r["analyzed"]
            or r["index_bytes"] is None
        ):
            raise ValueError(f"Use fresh, analyzed MariaDB uploads only: {path.name}")
        keys = (
            "dataset",
            "release",
            "scope",
            "server_version",
            "python",
            "primary_files",
            "input_files",
            "subject_codes",
            "min_channels",
            "max_channels",
            "recordings",
            "events",
            "values",
            "source_bytes",
            "duration_s",
        )
        key = tuple(r[k] for k in keys) + (
            json.dumps(r["rates_hz"]),
            r.get("source_manifest", ""),
        )
        grouped[key].append(r)
    for key, runs in sorted(grouped.items()):
        row = dict(zip(keys + ("rates_hz", "source_manifest"), key))
        row["runs"] = len(runs)
        for k in [
            "seconds",
            "values_per_s",
            "data_bytes",
            "index_bytes",
            "allocated_bytes",
            "growth_bytes",
            "query_ms",
        ]:
            row[k] = median(r[k] for r in runs)
        row["min_s"] = min(r["seconds"] for r in runs)
        row["max_s"] = max(r["seconds"] for r in runs)
        yield row


def build(folder):
    rows = list(summarize(folder))
    if not rows:
        raise ValueError("No runs")
    with (folder / "performance.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    lines = [
        r"\begin{tabular}{lrrrrrrrrr}",
        r"\hline",
        r"Dataset & Files & Runs & Channels & Events & Values & Source & Load & DB & Query \\",
        r" & & & & & & MiB & s & MiB & ms \\",
        r"\hline",
    ]
    for r in rows:
        ch = (
            str(r["min_channels"])
            if r["min_channels"] == r["max_channels"]
            else f"{r['min_channels']}--{r['max_channels']}"
        )
        dataset = r["dataset"].replace("_", r"\_")
        lines.append(
            " & ".join(
                [
                    dataset,
                    str(r["primary_files"]),
                    str(r["runs"]),
                    ch,
                    f"{r['events']:,}",
                    f"{r['values']:,}",
                    f"{r['source_bytes'] / 2**20:.2f}",
                    f"{r['seconds']:.3f}",
                    f"{r['allocated_bytes'] / 2**20:.2f}",
                    f"{r['query_ms']:.3f}",
                ]
            )
            + r" \\"
        )
    (folder / "performance.tex").write_text(
        "\n".join(lines + [r"\hline", r"\end{tabular}"]) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder)
