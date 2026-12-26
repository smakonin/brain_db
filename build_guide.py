"""Generate only explicitly approved static documentation inputs."""
import csv
from html import escape
import json
from pathlib import Path
import re
import shutil
from textwrap import indent

from docs.database_tables import database_tables
from docs.performance.select.channel_units import signal_label, source_label, unit_label

root=Path(__file__).resolve().parent
guide=root/"guide"
readme=(root/"README.md").read_text()
sections=re.split(r"(?m)^## [0-9]+\. ",readme)
def body(i):
    return sections[i].split("\n",1)[1].strip()

def page(name,text):
    (guide/f"{name}.md").write_text(text.strip()+"\n")

shutil.copyfile(root / "examples" / "remote_brain.py", guide / "remote_brain.py")
page("brainvis", (root / "BrainVis" / "README.md").read_text())
page("server","# Prepare the server\n\n"+sections[1]+"\n## "+sections[2]+"\n## "+sections[3]+"\n## "+sections[4])
page("tables", database_tables())
page("schema", """# Database structure

The [Database tables guide](tables.md) explains each table and gives an example for every field.

## Entity relationship diagram (ERD)

Start with `recording`. Each recording belongs to a dataset release, a coded subject and a use policy. Follow `channel` to find signal blocks and electrode positions, or `annotation` to find labelled events.

[![The 14 brain_db tables and foreign keys connecting recordings to subjects, channels, annotations, access policies and experiments](brain_db_erd.png)](brain_db_erd.pdf)

[Open PDF](brain_db_erd.pdf){ .md-button .md-button--primary }
[Full-size image](brain_db_erd.png){ .md-button }
[LaTeX source](brain_db_erd.tex){ .md-button }
[SQL schema](https://github.com/smakonin/brain_db/blob/main/brain_db.sql){ .md-button }

Arrows point to the referenced table. PK marks a primary key, FK a foreign key and UQ a unique key. When multiple fields share a PK label they form a composite key.

## Verify an import

""" + body(7))


def report_table(text, key):
    """Style the shared Markdown table without changing its GitHub rendering."""
    css = "results-table dataset-table" if key == "datasets" else "results-table"
    if key == "queries":
        text = text.replace("<!-- queries -->",
                            "Select a heading to sort, then select it again to reverse the order.\n\n<!-- queries -->")
    text = text.replace(f"<!-- {key} -->", f'<div class="{css}" markdown="1">')
    return text.replace(f"<!-- /{key} -->", '</div>\n\n<script src="../benchmark-sort.js?v=4" defer></script>')


def redirect_select():
    """Keep the old page and fragment links out of search, with a non-JS fallback."""
    target = "../performance/"
    (guide / "select/index.html").write_text(f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<title>Database performance · brain_db</title>
<meta name="robots" content="noindex">
<link rel="canonical" href="{target}">
<script>location.replace("{target}" + location.search + (location.hash || "#query-performance"))</script>
<meta http-equiv="refresh" content="0;url={target}#query-performance">
</head><body><a href="{target}#query-performance">Database performance</a></body></html>
""")


def moved_section(old, new):
    """Support bookmarks opened in a new tab or on an already loaded page."""
    return f"""<script>
function followSection() {{
    if (location.hash === "#{old}") location.replace("../{new}");
}}
window.addEventListener("hashchange", followSection);
followSection();
</script>"""


def details(title, content):
    return f'??? info "{title}"\n\n' + indent(content.strip(), "    ")


def classification_section(folder):
    """Render the public aggregate results without importing MOABB or accessing MariaDB."""
    results = json.loads((folder / "results.json").read_text())
    left, right = results["class_counts"]
    trials = results["trials"]
    correct = results["brain_db"]["pooled"]["correct"]
    if (results["same_predictions"] != trials
            or results["brain_db"]["pooled"] != results["MOABB"]["pooled"]):
        raise ValueError("Review the agreement statement before publishing different predictions")
    magnitude, exponent = f"{results['max_abs_difference_uV']:.2e}".split("e")
    table = [
        f"| Method | Left ({left}) | Right ({right}) | Correct | Accuracy | Balanced accuracy |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, metrics in (("Majority class", results["training_majority"]),
                          ("brain_db", results["brain_db"]["pooled"]),
                          ("MOABB", results["MOABB"]["pooled"])):
        (ll, lr), (rl, rr) = metrics["confusion_matrix"]
        if (results["class_order"] != ["left", "right"] or left + right != trials
                or [ll + lr, rl + rr] != [left, right] or ll + rr != metrics["correct"]
                or abs((ll + rr) / trials - metrics["accuracy"]) > 1e-12
                or abs((ll / left + rr / right) / 2 - metrics["balanced_accuracy"]) > 1e-12):
            raise ValueError(f"Inconsistent classification scores for {name}")
        table.append(f"| {name} | {ll} | {rr} | {ll + rr} | {metrics['accuracy']:.2%} "
                     f"| {metrics['balanced_accuracy']:.2%} |")
    # The query table already loads the deferred sorting script for this page.
    source = "https://github.com/smakonin/brain_db/blob/main/docs/performance/classification"
    methods = (folder / "README.md").read_text().split("\n## How we compared the readers\n", 1)[1]
    return "\n\n".join([
        "## MOABB classification",
        f"**The classifiers agreed on all {trials} trials.** Both identified the imagined hand correctly "
        f"on {correct} trials and made the same {trials - correct} errors. We compared brain_db and MOABB "
        f"at SFU using {results['recordings']} EEGMMI recordings from {results['subjects']} participants.",
        '<div class="results-table" markdown="1">\n\n' + "\n".join(table) + "\n\n</div>",
        "Left and Right count correct predictions out of the trials shown in parentheses. "
        "Balanced accuracy averages the fraction correct for each hand across all test trials.",
        f"The readers agreed on every cue label and onset. Across {results['paired_values']:,} paired "
        f"readings, the largest absolute difference was {magnitude} × 10<sup>{int(exponent)}</sup> µV.",
        f"[Python script]({source}/compare_readers.py) · [Requirements]({source}/requirements.txt) · "
        "[Aggregate results (JSON)](classification/results.json){ download=\"results.json\" } · "
        "[Reproduce the classification](#reproduce-the-classification)",
        "### How we compared the readers",
        methods.strip().replace("\n## Reproduce the classification", "\n### Reproduce the classification"),
    ])


report_dir = root / "docs" / "performance"
select = report_dir / "select"
(guide / "classification").mkdir(exist_ok=True)
shutil.copyfile(report_dir / "classification/results.json", guide / "classification/results.json")
select_files = ("summary.csv", "timings.csv", "expected.csv", "environment.json", "latency.svg")
for folder in ("select", "select/preview"):
    (guide / folder).mkdir(parents=True, exist_ok=True)
    for filename in select_files:
        shutil.copyfile(report_dir / folder / filename, guide / folder / filename)
for filename in ("imports.csv", "passes.csv", "report.pdf", "report.tex",
                 "datasets.tex", "queries.tex", "storage.sql", "recordings.sql", "rates.sql",
                 "channel_rates.csv", "channel_rates.sql"):
    shutil.copyfile(select / filename, guide / "select" / filename)
page("select/preview/index", (select / "preview/README.md").read_text())
page("licence","# Software and data rights\n\nThe following MIT licence applies to the software and original documentation. Obtain recordings under each provider’s separate terms.\n\n"+(root/"LICENSE").read_text())
loaders=["# Dataset loaders",body(5),"## Controlled collections",body(6),"## Commands by dataset"]
names=["BCICIV_1","BCICIV_2a","BCICIV_2b","BCICIV_3","BCICIV_4","EEGMMI","CHB-MIT","Sleep-EDF","HGD","OpenBMI","DEAP","SEED","DREAMER","TUEG","TUSZ"]
for i,name in enumerate(names):
    script=next(p for p in root.glob("load_*.py") if '"'+name+'"' in p.read_text())
    command=f"python {script.name}"
    example=command+" --download-only --sample" if i<10 else command+" --limit-files 1"
    if name in ("TUEG", "TUSZ"):
        example=command+" --check-access\n"+command+" --estimate\n"+command+" --download-only"
    loaders.append(f"### {name}\n\nInput directory — datasets/{name}/\n\n```bash\n{command} --help\n{example}\n```")
page("loaders","\n\n".join(loaders))
status_sql = root / "docs" / "performance" / "status.sql"
(guide / "status").mkdir(exist_ok=True)
shutil.copyfile(status_sql, guide / "status" / "status.sql")
page("status/index", """# Check upload status

Run this read-only query in your MariaDB client to see the latest committed recordings for all 15 datasets. The documentation site has no connection to your database.

[Download status.sql](status.sql){ download="status.sql" }

1. Connect to the server that hosts `brain_db` using an account with read access.
2. Open the downloaded file in your SQL editor or copy the query below. Execute the entire statement.
3. Run it again to refresh the counts. If your client keeps transactions open, use a fresh read connection to see new commits.

## Read the results

Each row shows the dataset, release, subject codes, committed recordings, target and progress. The inventory includes synthetic codes. The benchmark table counts only human subjects. A blank percentage means the target is unknown. A matching count still needs a source manifest check.

For OpenBMI release `100542`, the expected 324 files each contain training and test data with a rest segment before and after each. That gives 1,944 recordings. For the 12-participant DEAP subset, 100% means all 480 trials in that subset.

For DREAMER release `1.0.2`, the loader stores two recordings per trial. The 23 participants completed 18 trials each, giving 414 baselines and 414 stimulus recordings.

## Inventory query

```{ .sql .copy }
""" + status_sql.read_text().rstrip() + "\n```\n")
for name in ["brain_db_erd.pdf","brain_db_erd.png","brain_db_erd.tex","performance-note.pdf","pilot/performance.csv","pilot/performance.tex"]:
    (guide/name).parent.mkdir(exist_ok=True)
    shutil.copyfile(root/"docs"/name if name.startswith("brain_db_erd.") else root/"docs/performance"/name,guide/name)

# Publish import comparisons separately from whole-database query measurements.
profiles = select / "profiles"
with (select / "imports.csv").open(newline="") as stream:
    imports = list(csv.DictReader(stream))
with (select / "channel_rates.csv").open(newline="") as stream:
    channel_rates = list(csv.DictReader(stream))
if sorted(r["dataset"] for r in imports) != sorted(names):
    raise ValueError("The profile inventory differs from the dataset list")
dest = guide / "benchmarks"
dest.mkdir(exist_ok=True)
shutil.copyfile(report_dir / "benchmarks" / "benchmarks.pdf", dest / "pilot.pdf")
for filename in ["overview.png", "benchmarks.pdf", *(r["dataset"] + ".png" for r in imports)]:
    shutil.copyfile(profiles / filename, dest / filename)

summary, section = (report_dir / "README.md").read_text().split("## Dataset imports", 1)
intro = summary.split("[Two-page report", 1)[0].strip()
dataset_table, notes = section.split("<!-- /datasets -->", 1)
dataset_table = report_table(dataset_table + "<!-- /datasets -->", "datasets")
storage, notes = notes.split("[Per-dataset measurements]", 1)[0].split("**Load time**", 1)
storage = storage.replace("](select/profiles/benchmarks.pdf)", "](#dataset-profiles)")


def channel_details(row):
    groups = {}
    for channel in channel_rates:
        if channel["dataset"] == row["dataset"] and channel["release"] == row["release"]:
            key = (channel["fs_hz"], signal_label(channel), unit_label(channel),
                   channel["unit_confidence"], source_label(channel), channel["unit_reference"])
            groups.setdefault(key, []).append(channel)
    if not groups:
        if row["scope"] != "not loaded":
            raise ValueError(f"Missing channel rates for {row['dataset']}")
        return ("The loader expects 200 Hz for all 62 EEG channels. Units are unverified."
                if row["dataset"] == "SEED" else "No recordings loaded. Channel rates and units are unverified.")
    lines = []
    for (hz, kind, unit, confidence, source, reference), group in groups.items():
        counts = {int(c["recordings"]) for c in group}
        scope = f" · {next(iter(counts)):,} recordings" if len(counts) == 1 else ""
        labels = ", ".join(escape(c["source_label"]) for c in group)
        # Keep literal source labels such as CHB-MIT's "-" out of Markdown syntax.
        evidence = escape(source)
        if reference.startswith(("https://", "http://")):
            evidence += f' · <a href="{escape(reference)}">Reference</a>'
        elif reference and reference != source:
            evidence += " · " + escape(reference)
        lines.append(f"<strong>{escape(hz)} Hz · {escape(kind)} · {escape(unit)}{scope}</strong>"
                     f"<br>{escape(confidence.capitalize())} · {evidence}<br>{labels}")
    return details("Channel labels, rates and unit provenance", "\n\n".join(lines))


gallery = []
for row in imports:
    name = row["dataset"]
    anchor = name.lower()
    title = name.replace("BCICIV_", "BCI IV-")
    if name == "DEAP":
        title += " (subset)"
    dataset_table = dataset_table.replace(f"| {title} |", f"| [{title}](#{anchor}) |")
    alt = f"{name}, {row['scope']}, {int(row['recordings']):,} recordings"
    image = f"benchmarks/{name}.png?v=5"
    gallery.append(f'-   **{title}**{{ #{anchor} }}\n\n'
                   f'    [![{alt}]({image}){{ loading=lazy width=1530 height=1170 }}]({image})\n\n'
                   + indent(channel_details(row), "    "))

queries = report_table((select / "README.md").read_text(), "queries")
queries = queries.replace("](latency.svg)", "](select/latency.svg)").replace(
    "](preview/README.md)", "](select/preview/index.md)"
)
query_section = queries.split("### Reproduce and inspect", 1)[0].strip()
query_section = re.sub(r"(?m)^\[Full report.*\n\n", "", query_section)
howto = body(8).replace("docs/performance/select/storage.sql", "select/storage.sql")
setup, pilot = howto.split("### Reproduce the historical single-file pilot", 1)
pilot, gallery_commands = pilot.split("### Rebuild the charts, report and dataset profiles", 1)
pilot = pilot.replace("docs/performance/pilot/", "pilot/").replace(
    "(brain_import/metrics.py)", "(https://github.com/smakonin/brain_db/blob/main/brain_import/metrics.py)"
)
setup, benchmark = setup.split("### Benchmark SELECTs after the complete import", 1)
instructions = benchmark[benchmark.index("Wait for all planned"):benchmark.index("The four SELECTs")]

page("performance", "\n\n".join([
    intro,
    moved_section("dataset-imports", "benchmarks/#dataset-imports"),
    "[Two-page report (PDF)](select/report.pdf){ .md-button .md-button--primary } "
    "[Dataset benchmarks](benchmarks.md#dataset-imports){ .md-button } "
    "[MOABB classification](#moabb-classification){ .md-button }",
    '<span id="select-performance"></span>'
    '<span id="select-performance-after-loading"></span><span id="select-performance-after-import"></span>',
    query_section,
    "[Summary CSV](select/summary.csv) · [120 measured trials](select/timings.csv) · "
    "[Server settings](select/environment.json) · [LaTeX table](select/queries.tex)",
    '<span id="reproduce-and-inspect"></span>',
    "## Reproduce the measurements", instructions.strip(),
    "[Release inventory](select/expected.csv) · "
    "[Benchmark SQL and Python](https://github.com/smakonin/brain_db/blob/main/query_performance.py) · "
    "[Report source](select/report.tex) · [Latency chart](select/latency.svg)",
    details("Rebuild the charts, report and dataset profiles", gallery_commands),
    classification_section(report_dir / "classification"),
]))
redirect_select()

page("benchmarks", "\n\n".join([
    "# Dataset benchmarks",
    moved_section("select-performance", "performance/#query-performance"),
    "Compare file formats, sampling rates, subjects, recording hours, load times and compression across the 15 datasets. "
    "Select a heading to sort, then select it again to reverse the order. Select a dataset name "
    "to jump to its profile. For query timings across the entire database, "
    "see [Database performance](performance.md#query-performance).",
    "[Dataset CSV](select/imports.csv){ .md-button .md-button--primary } "
    "[All 15 profiles (PDF)](benchmarks/benchmarks.pdf?v=5){ .md-button } "
    "[Overview image](benchmarks/overview.png){ .md-button }",
    "## Dataset imports", dataset_table.strip(),
    storage.strip(),
    details("Load time, recording counts and dataset notes", "**Load time**" + notes),
    "[Import passes](select/passes.csv) · [LaTeX table](select/datasets.tex) · "
    "[Two-page report (PDF)](select/report.pdf)",
    "## Dataset profiles",
    "Select a dataset in the table to enlarge its profile. Open **Channel labels, rates and unit provenance** "
    "to see the source, confidence and reference for each group of channels. "
    "Counts refer to recordings containing each label with that rate and unit.",
    '<div class="grid cards profile-gallery" markdown>', "\n\n".join(gallery), "</div>",
    "## Reproduce the import benchmarks", setup.strip(),
    "[Rebuild the report and profiles](performance.md#reproduce-the-measurements)",
    details("Reproduce the historical single-file pilot", pilot),
    "[Earlier single-file pilot (PDF)](benchmarks/pilot.pdf) · [Two-file example (PDF)](performance-note.pdf)",
]))
