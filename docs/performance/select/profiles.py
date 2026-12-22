"""Generate the shared-database gallery from the published import measurements."""

import argparse
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

from channel_units import signal_label, source_label, unit_label
from tables import HERE, dataset_rows, duration, rows, savings_pct

sys.path.insert(0, str(HERE.parents[2]))
from benchmark_pages import SOURCES, escape

OUT = HERE / "profiles"
NOTES = {
    "DREAMER": "The restricted release includes 23 participants and 18 trials each. Each trial has a baseline and a stimulus recording. Stimulus annotations carry ratings of valence, arousal and dominance.",
    "BCICIV_1": "Four human participants contributed eight recordings. Recording hours and storage include the six synthetic recordings. The reader retains the original counts and the calibration cues.",
    "EEGMMI": "The first pass loaded one recording. The second loaded 1,525 more and skipped the existing recording. Both passes contribute to the totals. Run numbers distinguish executed and imagined movements.",
    "DEAP": "This restricted subset covers 12 of 32 participants and 40 trials per participant. The 32 EEG and eight auxiliary channels are retained. The figures apply only to the approved subset.",
    "Sleep-EDF": "Two passes loaded 71 and 126 recordings. The total excludes the pause. The first pass took about 19 min 53 s.",
    "OpenBMI": "Each file contains training and test data with rest periods before and after each task. The continuous EEG values in x already reflect the 0.1 µV resolution. Resting EEG and EMG retain inferred units.",
}

PREAMBLE = r"""\documentclass[11pt]{article}
\usepackage[paperwidth=8.5in,paperheight=6.5in,margin=.53in]{geometry}
\usepackage{fontspec,booktabs,xcolor}
\setmainfont{Times New Roman}
\definecolor{navy}{HTML}{152E44}
\definecolor{teal}{HTML}{006861}
\definecolor{tint}{HTML}{EEF6F5}
\usepackage[colorlinks=true,urlcolor=teal]{hyperref}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\newcommand{\heading}[2]{{\color{teal}\bfseries brain\_db \quad / \quad DATASET IMPORTS \hfill #1}\par
  \vspace{7pt}{\color{navy}\fontsize{20}{23}\selectfont\bfseries #2\par}\vspace{8pt}}
\newcommand{\topic}[1]{\par\vspace{7pt}{\color{teal}\bfseries #1}\par\vspace{2pt}}
\newcommand{\rate}[4]{\par\noindent\hangindent=182pt\makebox[56pt][l]{\bfseries #1}%
  \makebox[72pt][l]{\color{teal}\bfseries #2}\makebox[54pt][l]{\itshape #3}#4\par}
\newcommand{\stat}[3][.195]{\begin{minipage}[t]{#1\linewidth}\centering
  {\fontsize{15}{18}\selectfont\bfseries #2\par}{\small #3\par}\end{minipage}}
\begin{document}
\color{navy}\raggedright
\heading{21 DEC 2026}{Import time and storage by dataset}
"""


def sampling(row, channels):
    """Keep rate and calibration differences visible across recordings."""
    name = row["dataset"]
    if not channels:
        if row["scope"] != "not loaded":
            raise ValueError(f"Missing channel rates for {name}")
        return ("The loader expects 200 Hz for all 62 EEG channels. No recordings are available to verify units."
                if name == "SEED" else
                "No recordings have been loaded. Channel rates and units must be verified against the EDF headers.")
    groups = {}
    for c in channels:
        groups.setdefault((c["fs_hz"], unit_label(c), c["unit_confidence"]), []).append(c)
    if ({Decimal(key[0]) for key in groups} != set(map(Decimal, row["sampling_rates_hz"].split(";")))
            or sum(int(c["channel_instances"]) for c in channels) != int(row["channel_instances"])
            or any(c["release"] != row["release"] or not 0 < int(c["recordings"]) <= int(row["recordings"])
                   for c in channels)):
        raise ValueError(f"Channel inventory differs from the import for {name}")

    def line(hz, unit, confidence, description):
        return (r"\rate{" + f"{Decimal(hz):,f} Hz" + "}{" + escape(unit)
                + "}{" + escape(confidence.capitalize()) + "}{" + escape(description) + "}")

    if name == "OpenBMI":
        lines = []
        for label in ("Task EEG", "Resting EEG", "EMG"):
            group = [c for c in channels if signal_label(c) == label]
            (hz, unit, confidence, count), = {
                (c["fs_hz"], unit_label(c), c["unit_confidence"], int(c["recordings"])) for c in group
            }
            lines.append(line(hz, unit, confidence,
                              f"{label} · {len(group)} channels in {count:,} recordings."))
        return "\n".join(lines)

    if len(groups) == 1:
        description = {
            "BCICIV_1": "All 59 EEG channels in both human and synthetic recordings.",
            "BCICIV_2a": "All 22 EEG channels and the left, central and right EOG channels.",
            "BCICIV_2b": "Bipolar EEG channels C3, Cz and C4 and all three EOG channels.",
            "BCICIV_3": "All 10 MEG channels in every trial.",
            "BCICIV_4": "All ECoG channels in training and test recordings, plus five finger flexion channels during training.",
            "HGD": "All 128 EEG, two EOG and three EMG channels.",
        }
        return line(*next(iter(groups)), description.get(name, "All recorded channels."))

    lines = []
    for (hz, unit, confidence), group in sorted(groups.items(), key=lambda item: Decimal(item[0][0])):
        def describe(text):
            lines.append(line(hz, unit, confidence, text))

        if name == "EEGMMI":
            counts = {int(c["recordings"]) for c in group}
            if len(counts) != 1 or len(group) != 64:
                raise ValueError("Check the EEGMMI channel layout")
            describe(f"All 64 EEG channels in {counts.pop():,} recordings.")
        elif name == "DEAP":
            describe("GSR (channel 37). The manual gives ohms for skin resistance. The mirror lacks calibration metadata."
                     if unit == "Ω" else "EEG, EOG, EMG, respiration, plethysmography and temperature.")
        elif name == "CHB-MIT":
            if any(c["source_label"] != "-" for c in group):
                describe("All EEG, ECG and VNS channels.")
            for c in group:
                if c["source_label"] == "-":
                    describe(f"Separator channels labelled “-” ({c['recordings']} recordings).")
        elif name == "DREAMER":
            labels = ", ".join(c["source_label"] for c in group)
            describe(f"{len(group)} {group[0]['channel_type']} channels ({labels}).")
        else:
            # Sleep-EDF has two layouts. Submental EMG occurs at both 1 and 100 Hz.
            by_count = {}
            for c in group:
                label = c["source_label"]
                if unit == "Marker code":
                    label += f" [{c['unit']}]"
                by_count.setdefault(int(c["recordings"]), []).append(label)
            for count, labels in by_count.items():
                describe(f"{', '.join(labels)} ({count:,} recordings).")
    return "\n".join(lines)


def generate(records):
    metrics = list(dataset_rows())
    channel_rates = rows("channel_rates.csv")
    if {c["dataset"] for c in channel_rates} != {r["dataset"] for r in records if int(r["recordings"])}:
        raise ValueError("Channel rates and import inventory differ")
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
        metadata = [c for c in channel_rates if c["dataset"] == key]
        rates = sampling(row, metadata)
        sources_used = {}
        for c in metadata:
            ref = c["unit_reference"]
            label = escape(source_label(c))
            if ref.startswith("https://") and c["unit_source"] != "unknown":
                label = r"\href{" + ref.replace("#", r"\#") + "}{" + label + " (reference)}"
            sources_used[label] = None
        if metadata and all(c["unit_source"] == "unknown" for c in metadata):
            ref = metadata[0]["unit_reference"]
            if ref.startswith("https://"):
                sources_used = {r"\href{" + ref + "}{No scale confirmed (reference)}": None}
        if sources_used:
            rates += r"\par{\small\color{teal}Unit evidence · " + " / ".join(sources_used) + r"\par}"
        dense = rates.count(r"\rate{") > 4
        if dense:
            rates = r"{\fontsize{9.5}{10.5}\selectfont " + rates + r"\par}"
        text.extend([
            r"\clearpage\normalsize\heading{" + f"{i:02d} / {len(records)}" + "}{" + escape(title) + "}",
            r"\textbf{" + scope + r"}\hfill " + fmt + r" \quad / \quad " + expected
            + (r"\par\vspace{6pt}" if dense else r"\par\vspace{13pt}"),
            r"\begingroup\setlength{\fboxsep}{7pt}\colorbox{tint}{\begin{minipage}{\dimexpr\linewidth-14pt\relax}",
            r"\hfill".join(r"\stat{" + v + "}{" + label + "}" for v, label in
                           zip((subjects, count, channels, hours, time),
                               ("Subjects", "Recordings", "Channels", "Recording hours", "Load time"))),
            r"\par\vspace{7pt}{\color{teal}\hrule}\vspace{7pt}",
            r"\hfill".join(r"\stat{" + v + "}{" + label + "}" for v, label in
                           zip((size, raw, signals, ratio, savings.replace("%", r"\%")),
                               ("DB growth (MiB)", "Uncompressed (MiB)", "Compressed (MiB)", "Compression ratio", "Storage savings"))),
            r"\end{minipage}}\endgroup\par",
            r"\topic{Sampling frequency, unit and confidence by channel}",
            rates,
            r"\topic{Import scope}", detail,
            r"\topic{Recording structure}", NOTES.get(key, note),
            r"\vfill{\small\color{teal}\hrule}\vspace{6pt}",
            r"\small Channels are counted per recording. Load time excludes downloads. DB growth estimates the change in allocated "
            r"space during import. The ratio divides original by compressed signal bytes. One MiB is 1,048,576 bytes.\par",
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
