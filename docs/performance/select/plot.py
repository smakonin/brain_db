"""Check the timing statistics and draw each query on a shared log scale."""

import argparse
import csv
import math
import statistics
from pathlib import Path


LABELS = {
    "catalogue": "Release counts",
    "high_density": "High-density EEG",
    "events": "Annotation counts",
    "signal_blocks": "Signal blocks",
}


def read(folder):
    with (folder / "summary.csv").open(newline="") as f:
        summary = list(csv.DictReader(f))
    with (folder / "timings.csv").open(newline="") as f:
        runs = list(csv.DictReader(f))
    if [r["query"] for r in summary] != list(LABELS) or len(runs) != sum(
        int(r["trials"]) for r in summary
    ):
        raise ValueError("Unexpected query set or number of measurements")
    series = {}
    for row in summary:
        name, n = row["query"], int(row["trials"])
        raw = [r for r in runs if r["query"] == name]
        if [int(r["trial"]) for r in raw] != list(range(1, n + 1)):
            raise ValueError(f"Missing or repeated trial for {name}")
        ms = [int(r["elapsed_ns"]) / 1e6 for r in raw]
        expected = min(ms), statistics.median(ms), sorted(ms)[math.ceil(n * .95) - 1], max(ms)
        for key, value in zip(("min_ms", "median_ms", "p95_ms", "max_ms"), expected):
            if value <= 0 or round(value, 4) != float(row[key]):
                raise ValueError(f"Check {key} for {name}")
        series[name] = ms
    return series


def draw(folder):
    series = read(folder)
    low = math.floor(math.log10(min(min(v) for v in series.values())))
    high = math.ceil(math.log10(max(max(v) for v in series.values())))
    high = max(low + 1, high)

    def x(ms):
        return 202 + 432 * (math.log10(ms) - low) / (high - low)

    elements = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 330" role="img">',
        '<title>SELECT latency in milliseconds on a logarithmic scale</title>',
        '<rect width="820" height="330" rx="12" fill="#f4f8f8"/>',
        '<g fill="#163753" font-family="Times New Roman, Times, serif" font-size="19">',
        '<g fill="#075a59" font-weight="bold"><text x="22" y="34">Query</text>',
        '<text x="418" y="34" text-anchor="middle">Elapsed time (ms, log scale)</text>',
        '<text x="798" y="34" text-anchor="end">Median (ms)</text></g>',
    ]
    for power in range(low, high + 1):
        pos = x(10 ** power)
        label = f"{10 ** power:,}" if power >= 0 else f"{10 ** power:g}"
        elements.extend([
            f'<path d="M{pos:.2f} 50v208" stroke="#cbdbdf"/>',
            f'<text x="{pos:.2f}" y="279" text-anchor="middle" font-size="16">{label}</text>',
        ])
    for i, (name, ms) in enumerate(series.items()):
        y, median = 76 + i * 52, statistics.median(ms)
        elements.extend([
            f'<text x="22" y="{y+6}">{LABELS[name]}</text>',
            f'<path d="M{x(min(ms)):.2f} {y}H{x(max(ms)):.2f}" stroke="#508889" stroke-width="2"/>',
            f'<text x="798" y="{y+6}" text-anchor="end" font-weight="bold">{median:,.3f}</text>',
        ])
        for j, value in enumerate(ms):
            dy = ((j % 5) - 2) * 5
            elements.append(
                f'<circle cx="{x(value):.2f}" cy="{y+dy}" r="3.8" fill="#087c77" opacity=".72">'
                f'<title>Trial {j+1} · {value:,.4f} ms</title></circle>'
            )
        elements.append(f'<path d="M{x(median):.2f} {y-16}v32" stroke="#a14317" stroke-width="3"/>')
    elements.extend([
        '<circle cx="26" cy="308" r="4" fill="#087c77"/>',
        '<text x="39" y="314" font-size="17">One execution</text>',
        '<path d="M178 299v18" stroke="#a14317" stroke-width="3"/>',
        '<text x="190" y="314" font-size="17">Median</text>',
        '<text x="798" y="314" text-anchor="end" font-size="17">Each step to the right is 10× slower.</text>',
        '</g></svg>',
    ])
    (folder / "latency.svg").write_text("\n".join(elements) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="directory with summary.csv and timings.csv")
    draw(parser.parse_args().folder)
