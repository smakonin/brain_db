"""Generate the shared-database gallery from the published import measurements."""

import argparse
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

from tables import HERE, dataset_rows, duration, rows, savings_pct

sys.path.insert(0, str(HERE.parents[2]))
from benchmark_pages import SOURCES, escape

OUT = HERE / "profiles"
NOTES = {
    "DREAMER": "The restricted release includes 23 participants and 18 trials each. Each trial has a baseline and a stimulus recording. The reader retains 14 EEG channels at 128 Hz and two ECG channels at 256 Hz. Stimulus annotations carry ratings of valence, arousal and dominance.",
    "BCICIV_1": "Four human participants contributed eight recordings. Recording hours and storage include the six synthetic recordings. The reader retains the original counts and the calibration cues.",
    "EEGMMI": "The first pass loaded one recording. The second loaded 1,525 more and skipped the existing recording. Both passes contribute to the totals. Run numbers distinguish executed and imagined movements.",
    "DEAP": "This restricted subset covers 12 of 32 participants and 40 trials per participant. The 32 EEG and eight auxiliary channels are retained. The figures apply only to the approved subset.",
    "Sleep-EDF": "The first pass loaded 71 recordings in approximately 19 min 53 s. Its allocation change comes from adjacent snapshots. The retry loaded the remaining 126 in 27 min 14 s. The total excludes the intervening pause.",
    "OpenBMI": "All 54 participants contributed two sessions and three tasks. Each of the 324 files produced training and test recordings with separate rest periods before and after each. Some recordings include EMG.",
}

PREAMBLE = r"""\documentclass[11pt]{article}
\usepackage[paperwidth=8.5in,paperheight=6.5in,margin=.53in]{geometry}
\usepackage{fontspec,booktabs,xcolor}
\setmainfont{Times New Roman}
\definecolor{navy}{HTML}{152E44}
\definecolor{teal}{HTML}{006861}
\definecolor{tint}{HTML}{EEF6F5}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\newcommand{\heading}[2]{{\color{teal}\bfseries brain\_db \quad / \quad DATASET IMPORTS \hfill #1}\par
  \vspace{7pt}{\color{navy}\fontsize{20}{23}\selectfont\bfseries #2\par}\vspace{8pt}}
\newcommand{\topic}[1]{\par\vspace{10pt}{\color{teal}\bfseries #1}\par\vspace{2pt}}
\newcommand{\stat}[3][.195]{\begin{minipage}[t]{#1\linewidth}\centering
  {\fontsize{15}{18}\selectfont\bfseries #2\par}{\small #3\par}\end{minipage}}
\begin{document}
\color{navy}\raggedright
\heading{21 DEC 2026}{Import time and storage by dataset}
"""


def generate(records):
    metrics = list(dataset_rows())
    sources = {key: (title, expected, note) for key, title, expected, _, note in SOURCES}
    if len(metrics) != len(records) + 1 or set(sources) != {r["dataset"] for r in records}:
        raise ValueError("Inventory and gallery dataset lists differ")
    text = [PREAMBLE, r"{\small\setlength{\tabcolsep}{3pt}\renewcommand{\arraystretch}{1.07}",
            (HERE / "datasets.tex").read_text(), r"\par}\vspace{6pt}",
            r"\small Subj. counts distinct human subjects within each dataset. Rec. counts recordings. Rec. Hours sums each recording's "
            r"longest channel, including synthetic recordings. Load times round up to whole minutes (01h12 means 1 hour 12 minutes). "
            r"Ch. counts channels. Hz lists distinct sampling rates across all channels, separated by slashes. "
            r"TSV denotes tab-separated text and MAT denotes MATLAB files. "
            r"Comp. gives compressed signal size rounded to whole MiB. Ratio divides original by compressed bytes. Totals use unrounded data. "
            r"Dashes mark unavailable values. "
            r"\textsuperscript{\textdagger} The first Sleep-EDF pass uses job-log timing."]
    for i, row in enumerate(records, 1):
        key = row["dataset"]
        title, expected, note = sources[key]
        _, fmt, subjects, count, channels, _, hours, *_ = metrics[i-1]
        fmt = {"MAT": "MATLAB", "DAT": "Preprocessed .dat"}.get(fmt, fmt)
        if key == "TUSZ":
            fmt += " + CSV"
        time = size = raw = signals = ratio = savings = "—"
        loaded = int(row["recordings"]) > 0
        if loaded:
            time = duration(Decimal(row["load_seconds"]), with_seconds=True)
            if row["approximate_time"] == "1":
                time += "†"
            source = int(row["uncompressed_signal_bytes"])
            stored = int(row["compressed_signal_bytes"])
            signals = f"{stored / 2**20:,.2f}"
            size = f"{int(row['db_growth_bytes']) / 2**20:,.2f}"
            raw = f"{source / 2**20:,.2f}"
            ratio = f"{source / stored:.2f}×"
            savings = f"{savings_pct(source, stored):.2f}%"
            scope = {"DEAP": "Restricted subset", "DREAMER": "Complete import (restricted)"}.get(key, "Complete import")
            files = int(row["primary_files"])
            detail = (f"{files:,} primary file{'s' if files != 1 else ''}, "
                      f"{int(row['channel_samples']):,} channel samples and "
                      f"{int(row['annotations']):,} annotations. "
                      f"The {int(row['signal_blocks']):,} signal blocks contain "
                      f"{int(row['uncompressed_signal_bytes']):,} bytes before compression and "
                      f"{int(row['compressed_signal_bytes']):,} bytes after compression.")
        else:
            scope = "Awaiting authorized files"
            detail = "No recordings were loaded. Timing and storage measurements are unavailable."
        time = time.replace("†", r"\textsuperscript{\textdagger}")
        text.extend([
            r"\clearpage\normalsize\heading{" + f"{i:02d} / {len(records)}" + "}{" + escape(title) + "}",
            r"\textbf{" + scope + r"}\hfill " + fmt + r" \quad / \quad " + expected + r"\par\vspace{13pt}",
            r"\begingroup\setlength{\fboxsep}{7pt}\colorbox{tint}{\begin{minipage}{\dimexpr\linewidth-14pt\relax}",
            r"\hfill".join(r"\stat{" + v + "}{" + label + "}" for v, label in
                           zip((subjects, count, channels, hours, time),
                               ("Subjects", "Recordings", "Channels", "Recording hours", "Load time"))),
            r"\par\vspace{7pt}{\color{teal}\hrule}\vspace{7pt}",
            r"\hfill".join(r"\stat{" + v + "}{" + label + "}" for v, label in
                           zip((size, raw, signals, ratio, savings.replace("%", r"\%")),
                               ("DB growth (MiB)", "Uncompressed (MiB)", "Compressed (MiB)", "Compression ratio", "Storage savings"))),
            r"\end{minipage}}\endgroup\par",
            r"\topic{Import scope}", detail,
            r"\topic{Recording structure}", NOTES.get(key, note),
            r"\vfill{\small\color{teal}\hrule}\vspace{6pt}",
            r"\small Channels are counted per recording. Load time (hh:mm:ss) excludes downloads. "
            r"DB growth estimates the change in shared data and index allocation during import. "
            r"The ratio divides uncompressed signal bytes by compressed signal bytes. One MiB is 1,048,576 bytes.\par",
        ])
    text.append(r"\end{document}")
    (OUT / "benchmarks.tex").write_text("\n".join(text) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", action="store_true", help="render the compiled PDF to PNGs")
    OUT.mkdir(exist_ok=True)
    records = rows("imports.csv")
    if parser.parse_args().render:
        for i, name in enumerate(["overview", *(r["dataset"] for r in records)], 1):
            subprocess.run(["pdftoppm", "-f", str(i), "-l", str(i), "-singlefile", "-r", "180",
                            "-png", "benchmarks.pdf", name], cwd=OUT, check=True)
    else:
        generate(records)
