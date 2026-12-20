"""Create a combined table and 15 printable benchmark profiles.

Supply only aggregate JSON reports from isolated imports. No database access.
"""
import argparse
from pathlib import Path
from performance import summarize

SOURCES = [
    ("BCICIV_1","BCI Competition IV, dataset 1","59 EEG","ASCII", "Human and synthetic cases are identified separately. Each count represents 0.1 microvolt. Only calibration markers supply observed imagery classes."),
    ("BCICIV_2a","BCI Competition IV, dataset 2a","22 EEG + 3 EOG","GDF","The reader maps 22 EEG positions, retains three eye-movement channels and distinguishes four cued motor imagery classes."),
    ("BCICIV_2b","BCI Competition IV, dataset 2b","3 EEG + 3 EOG","GDF","The three bipolar EEG channels measure the sensorimotor region. Three EOG channels remain available for artifact analysis."),
    ("BCICIV_3","BCI Competition IV, dataset 3","10 MEG","MATLAB","Each trial is a separate recording. Training trials carry movement directions. The original test trials lack class labels."),
    ("BCICIV_4","BCI Competition IV, dataset 4","48–64 ECoG","MATLAB","A training recording includes five additional glove signals. The electrode order was scrambled in the release. Training and test recordings have different channel counts."),
    ("EEGMMI","EEG Motor Movement/Imagery","64 EEG","EDF+","The sample contains unilateral hand imagery. Class labels are interpreted using the run number. The reader preserves the source labels and maps channel names for selection."),
    ("CHB-MIT","CHB-MIT Scalp EEG","Variable","EDF","The seizure summary provides interval boundaries. The channel ordinal distinguishes repeated bipolar labels. Cases 01 and 21 correspond to the same participant."),
    ("DEAP","DEAP","32 EEG + 8 auxiliary","MATLAB","Use the preprocessed MATLAB distribution. The four ratings are valence, arousal, dominance and liking. Baseline and stimulus intervals have different roles."),
    ("SEED","SEED","62 EEG","MATLAB","Use the original preprocessed trial matrices and the accompanying label file. Sessions are ordered within a participant. Supply all sessions together."),
    ("Sleep-EDF","Sleep-EDF Expanded","2 EEG + auxiliary","EDF","The reader matches the polysomnogram to its hypnogram. A low-rate auxiliary channel retains its own sample rate. Stage annotations can extend beyond the waveform."),
    ("TUEG","Temple University Hospital EEG","Variable","EDF","The reader handles the waveform tree. Clinical narratives are excluded. Check references, montage codes and channel naming against the acquired release."),
    ("HGD","High Gamma Dataset","128 EEG + auxiliary","EDF","Training and test partitions are preserved. The import includes the auxiliary eye and muscle channels supplied alongside the high-density EEG."),
    ("DREAMER","DREAMER","14 EEG + 2 ECG","MATLAB","EEG and ECG have independent sampling rates. The reader stores baseline and stimulus segments separately, with ratings attached to the stimulus."),
    ("TUSZ","Temple University Hospital Seizure Detection","Variable","EDF + CSV","The event table keeps binary and multiclass seizure layers separate. Check for overlapping participants before combining TUSZ with TUEG."),
    ("OpenBMI","OpenBMI","62 EEG + auxiliary","MATLAB","The example uses motor imagery. The reader preserves available EMG, training and test partitions, and separately supplied rest arrays. Derived epochs are excluded from storage."),
]
CONTROLLED={"DEAP","SEED","DREAMER","TUEG","TUSZ"}


def escape(s):
    return str(s).replace("_", r"\_").replace("&",r"\&")


def metrics(r):
    if not r:
        return ["---"]*7
    ch=str(r["min_channels"])
    if r["max_channels"]!=r["min_channels"]:
        ch+=f'--{r["max_channels"]}'
    return [str(r["runs"]),ch,f'{r["events"]:,}',f'{r["values"]:,}',
            f'{r["seconds"]:.3f}',f'{r["allocated_bytes"]/2**20:.2f}',f'{r["query_ms"]:.3f}']


def measured_scope(r):
    def count(n, noun):
        return f"{n:,} {noun}" + ("" if n == 1 else "s")

    primary = r["primary_files"]
    companions = r["input_files"] - primary
    files = count(primary, "primary file")
    if companions:
        files += " and " + count(companions, "companion file")
    timing = (
        f'Load times ranged from {r["min_s"]:.3f} to {r["max_s"]:.3f} s. '
        if r["runs"] > 1 else "One timed run is available. "
    )
    return (
        f'The input comprised {files} ({r["source_bytes"]/2**20:.2f} MiB). '
        f'The reader stored {count(r["recordings"], "recording")}. '
        f'{timing}Median throughput was {r["values_per_s"]:,.0f} channel values per second.'
    )


def generate(folder, dest):
    rows=list(summarize(folder))
    results={row["dataset"]:row for row in rows}
    if len(results)!=len(rows):
        raise ValueError("Provide one comparable group of trials per dataset")
    dest.mkdir(parents=True,exist_ok=True)
    text=[r"""\documentclass[11pt]{article}
\usepackage[paperwidth=8.5in,paperheight=6.5in,margin=0.55in]{geometry}
\usepackage{fontspec,graphicx,xcolor,booktabs}
\setmainfont{Times New Roman}
\definecolor{navy}{HTML}{152E44}
\definecolor{teal}{HTML}{006861}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\setlength{\parskip}{6pt}
\newcommand{\heading}[2]{{\color{teal}\bfseries BRAIN\_DB \quad / \quad IMPORT BENCHMARK \hfill #1}\par
{\color{navy}\fontsize{19}{22}\selectfont\bfseries #2}\par}
\newcommand{\topic}[1]{\par{\color{navy}\bfseries #1}\par}
\begin{document}
\heading{OVERVIEW}{Import performance across 15 collections}
\small
\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}lrrrrrrr@{}}
\toprule
Dataset & Runs & Channels & Events & Values & Load (s) & DB (MiB) & Query (ms)\\
\midrule"""]
    for key,*_ in SOURCES:
        text.append(" & ".join([escape(key)]+metrics(results.get(key)))+r" \\")
    text.append(r"""\bottomrule
\end{tabular*}
Entries show medians across fresh databases. Dashes indicate missing measurements. Channel counts include auxiliary signals. The following pages specify the input files and recording counts. Source sizes and protocols differ across collections.""")
    for i,(key,title,expected,fmt,note) in enumerate(SOURCES,1):
        r=results.get(key)
        text.append(r"\clearpage\normalsize\heading{"+f"{i:02d} / 15"+"}{"+escape(title)+"}")
        text.append(r"\textbf{Source format} \quad "+fmt+r"\hfill \textbf{Expected channels} \quad "+expected+r"\par")
        text.append(r"""\renewcommand{\arraystretch}{1.2}
\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}rrrrrrr@{}}
\toprule Runs & Channels & Events & Values & Load (s) & DB (MiB) & Query (ms)\\
\midrule""")
        text.append(" & ".join(metrics(r))+r" \\ \bottomrule\end{tabular*}")
        if r:
            text.append(r"\topic{Measured scope}")
            text.append(measured_scope(r))
        else:
            text.append(r"\topic{Measurement status}")
            text.append("Access approval is required. The reader was exercised with a synthetic fixture. No real-file timing or storage measurement is available." if key in CONTROLLED else "The benchmark has not yet produced a completed import for this source. No timing or storage figures have been inferred.")
        text.append(r"\topic{Reading the recording}")
        text.append(note)
        text.append(r"""\topic{Benchmark method}
Each run uses a fresh MariaDB database. Load time includes decoding, source hashing, compression and committed inserts. It excludes downloading, schema setup and measurement queries. Database size is the estimated allocation for data and indexes after refreshing table statistics. Query time is the median of five annotation counts grouped by action.\par
{\small\color{teal}Load and query times are medians. The database allocation includes the empty schema.}""")
    text.append(r"\end{document}")
    (dest/"benchmarks.tex").write_text("\n".join(text)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("dest",type=Path)
    args=parser.parse_args()
    generate(args.folder,args.dest)
