"""Verify the published CSVs and rebuild the Markdown and LaTeX tables."""

import csv
import math
import statistics
from decimal import Decimal
from pathlib import Path

from plot import LABELS, read

HERE = Path(__file__).resolve().parent


def rows(name):
    with (HERE / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def duration(seconds, *, with_seconds=False):
    if with_seconds:
        hours, remainder = divmod(round(seconds), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02}:{minutes:02}:{seconds:02}"
    hours, minutes = divmod(math.ceil(seconds / 60), 60)
    return f"{hours:02}h{minutes:02}"


def savings_pct(raw, compressed):
    return 100 * (raw - compressed) / raw


def compression(raw, compressed):
    return f"{raw / compressed:.2f}×", f"{savings_pct(raw, compressed):.1f}%"


def dataset_rows():
    passes = rows("passes.csv")
    imports = rows("imports.csv")
    expected = {(r["dataset"], r["release"]): int(r["recordings"]) for r in rows("expected.csv")}
    observed = {(r["dataset"], r["release"]): int(r["recordings"]) for r in imports
                if r["scope"] != "not loaded"}
    if observed != expected or len(imports) != len({r["dataset"] for r in imports}):
        raise ValueError("Check the imported releases against expected.csv")
    # Allocation changes outside timed imports are not attributable to a dataset.
    between = 0
    for previous, current in zip(passes, passes[1:]):
        delta = int(current["db_before_bytes"]) - int(previous["db_after_bytes"])
        if delta != int(current.get("between_passes_bytes", 0)):
            raise ValueError("Unexplained allocation change between passes")
        between += delta
    for p in passes:
        if int(p["db_after_bytes"]) - int(p["db_before_bytes"]) != int(p["db_growth_bytes"]):
            raise ValueError("Inconsistent allocation measurement")
    total_bytes, total_raw, total_signal, total_time = 0, 0, 0, Decimal(0)
    total_subjects, total_seconds = 0, Decimal(0)
    for r in imports:
        dataset = r["dataset"]
        label = dataset.replace("BCICIV_", "BCI IV-")
        fmt = r["source_format"]
        if fmt not in {"TSV", "GDF", "MAT", "EDF", "EDF+", "DAT"}:
            raise ValueError(f"Unknown signal format for {dataset}: {fmt}")
        if r["scope"] == "not loaded":
            if (int(r["recordings"]) or r["load_seconds"] or r["db_growth_bytes"]
                    or r["compressed_signal_bytes"] or r["signal_blocks"]
                    or r["uncompressed_signal_bytes"] or r["compression_ratio"]
                    or r["storage_savings_pct"] or int(r["subjects"]) or int(r["synthetic_recordings"])
                    or r["recording_seconds"] or r["recording_hours"] or r["sampling_rates_hz"]):
                raise ValueError(f"Unexpected measurements for {dataset}")
            yield [label, fmt, "0", "0", *["—"] * 7]
            continue
        rates = [Decimal(v) for v in r["sampling_rates_hz"].split(";")]
        if any(not hz.is_finite() or hz <= 0 for hz in rates) or rates != sorted(set(rates)):
            raise ValueError(f"Expected distinct positive sampling rates in ascending order for {dataset}")
        hz = "/".join(f"{v:f}" for v in rates)
        signal = int(r["compressed_signal_bytes"])
        raw = int(r["uncompressed_signal_bytes"])
        blocks = int(r["signal_blocks"])
        if not (int(r["channel_instances"]) <= blocks <= signal
                and blocks <= int(r["channel_samples"]) <= 32768 * blocks):
            raise ValueError(f"Inconsistent compressed signal measurements for {dataset}")
        if raw < int(r["channel_samples"]) or r["compression_ratio"] != f"{raw / signal:.6f}":
            raise ValueError(f"Inconsistent compression ratio for {dataset}")
        savings = savings_pct(raw, signal)
        if r["storage_savings_pct"] != f"{savings:.6f}":
            raise ValueError(f"Inconsistent storage savings for {dataset}")
        parts = [p for p in passes if p["dataset"] == dataset and p["release"] == r["release"]]
        growth = sum(int(p["db_growth_bytes"]) for p in parts)
        elapsed = sum(Decimal(p["load_seconds"]) for p in parts)
        count = sum(int(p["new_recordings"]) for p in parts)
        if (len(parts) != int(r["passes"]) or growth != int(r["db_growth_bytes"])
                or count != int(r["recordings"]) or elapsed != Decimal(r["load_seconds"])):
            raise ValueError(f"Inconsistent import totals for {dataset}")
        if dataset == "DEAP":
            label += " (subset)"
        subjects = int(r["subjects"])
        synthetic = int(r["synthetic_recordings"])
        seconds = Decimal(r["recording_seconds"])
        if (not 0 <= subjects <= count - synthetic <= count or seconds <= 0
                or r["recording_hours"] != f"{seconds / 3600:.6f}"):
            raise ValueError(f"Inconsistent subject count or recording hours for {dataset}")
        lo, hi = r["channels_min"], r["channels_max"]
        time = duration(elapsed)
        if r["approximate_time"] == "1":
            time += "†"
        yield [label, fmt, f"{subjects:,}", f"{count:,}", lo if lo == hi else f"{lo}–{hi}", hz,
               f"{seconds / 3600:,.2f}", time, f"{signal / 2**20:,.0f}", *compression(raw, signal)]
        total_subjects += subjects
        total_seconds += seconds
        total_bytes += growth
        total_raw += raw
        total_signal += signal
        total_time += elapsed
    if total_bytes + between != int(passes[-1]["db_after_bytes"]) - int(passes[0]["db_before_bytes"]):
        raise ValueError("Database growth does not reconcile")
    yield ["Total", "—", f"{total_subjects:,}", f"{sum(expected.values()):,}", "—", "—",
           f"{total_seconds / 3600:,.2f}", duration(total_time) + "†",
           f"{total_signal / 2**20:,.0f}", *compression(total_raw, total_signal)]


def query_rows():
    series = read(HERE)  # Round directly from the trials after checking the summary.
    inventory = rows("expected.csv")
    recordings = sum(int(r["recordings"]) for r in inventory)
    for r in rows("summary.csv"):
        if int(r["releases"]) != len(inventory) or int(r["recordings"]) != recordings:
            raise ValueError("Re-run the SELECT measurements for the current inventory")
        times = sorted(series[r["query"]])
        values = times[0], statistics.median(times), times[math.ceil(.95 * len(times)) - 1], times[-1]
        yield [LABELS[r["query"]], f'{int(r["rows"]):,}', *(f"{x:,.3f}" for x in values)]


def render(name, heading, table, document):
    def md(row):
        return "| " + " | ".join(row) + " |"

    def tex(row):
        return (" & ".join(row) + r" \\").replace("–", "--").replace("—", "---").replace(
            "†", r"\textsuperscript{\textdagger}").replace("%", r"\%")

    labels = 2 if name == "datasets" else 1
    n = len(heading) - labels
    markdown = [md(heading), "|" + "---|" * labels + "---:|" * n]
    tex_heading = [r"\shortstack[r]{" + h.replace(" ", r"\\", 1) + "}"
                   if name == "datasets" and " " in h else h for h in heading]
    latex = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}" + "l" * labels + "r" * n + "@{}}",
             r"\toprule", tex(tex_heading), r"\midrule"]
    for row in table:
        if row[0] == "Total":
            latex.append(r"\midrule")
            markdown.append(md([f"**{v}**" for v in row]))
            latex.append(tex([r"\textbf{" + v + "}" for v in row]))
        else:
            markdown.append(md(row))
            latex.append(tex(row))
    latex.extend([r"\bottomrule", r"\end{tabular*}"])
    (HERE / f"{name}.tex").write_text("\n".join(latex) + "\n", encoding="utf-8")
    start, end = f"<!-- {name} -->", f"<!-- /{name} -->"
    doc = document.read_text(encoding="utf-8")
    before, body = doc.split(start)
    _, after = body.split(end)
    document.write_text(before + start + "\n\n" + "\n".join(markdown) + "\n\n" + end + after,
                        encoding="utf-8")


if __name__ == "__main__":
    render("datasets", ["Dataset", "Format", "Subj.", "Rec.", "Ch.", "Hz", "Rec. Hours",
                        "Load time", "Comp. (MiB)", "Ratio", "Savings"],
           dataset_rows(), HERE.parent / "README.md")
    render("queries", ["Query", "Rows", "Min (ms)", "Median (ms)", "P95 (ms)", "Max (ms)"],
           query_rows(), HERE / "README.md")
