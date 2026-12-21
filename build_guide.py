"""Generate only explicitly approved static documentation inputs."""
import csv
from pathlib import Path
import re
import shutil

root=Path(__file__).resolve().parent
guide=root/"guide"
readme=(root/"README.md").read_text()
sections=re.split(r"(?m)^## [0-9]+\. ",readme)
def body(i):
    return sections[i].split("\n",1)[1].strip()

def page(name,text):
    (guide/f"{name}.md").write_text(text.strip()+"\n")

page("brainvis", (root / "BrainVis" / "README.md").read_text())
page("server","# Prepare the server\n\n"+sections[1]+"\n## "+sections[2]+"\n## "+sections[3]+"\n## "+sections[4])
page("schema", """# Database structure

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
    text = text.replace(f"<!-- {key} -->", f'<div class="{css}" markdown="1">')
    return text.replace(f"<!-- /{key} -->", "</div>")


def select_page(name, files, text):
    source = root / "docs" / "performance" / name
    dest = guide / name
    dest.mkdir(parents=True, exist_ok=True)
    page(f"{name}/index", text)
    for filename in files:
        shutil.copyfile(source / filename, dest / filename)


report_dir = root / "docs" / "performance"
intro = (report_dir / "README.md").read_text().split("## Single-file import pilot", 1)[0]
intro = intro.replace("select/README.md", "select/index.md").replace(
    "select/preview/README.md", "select/preview/index.md"
)
intro = report_table(intro, "datasets")
intro = intro.replace("select/profiles/benchmarks.pdf", "benchmarks/benchmarks.pdf")
dataset_section = intro[intro.index("## Dataset imports"):intro.index("## SELECT performance")]
select_files = ("summary.csv", "timings.csv", "expected.csv", "environment.json", "latency.svg")
preview = (report_dir / "select/preview/README.md").read_text()
select_page("select/preview", select_files, preview)
results = (report_dir / "select/README.md").read_text()
results = report_table(results, "queries")
results = results.replace("../README.md#dataset-imports", "#dataset-imports").replace(
    "preview/README.md", "preview/index.md"
)
results = results.replace("## How the benchmark ran",
                          dataset_section.replace("](select/", "](") + "## How the benchmark ran")
select_page("select", select_files + ("imports.csv", "passes.csv", "report.pdf",
            "report.tex", "datasets.tex", "queries.tex"), results)
page("performance",intro + "## Reproduce the measurements\n\n" + body(8).replace("docs/performance/pilot/","pilot/").replace("(brain_import/metrics.py)", "(https://github.com/smakonin/brain_db/blob/main/brain_import/metrics.py)")+"\n\n[Open the two-file example](performance-note.pdf)")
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

Each row shows the dataset, release, subject count, committed recordings, target and progress. A blank percentage means the target is unknown. A matching count still needs a source manifest check.

For OpenBMI release `100542`, the expected 324 files each contain training and test data with a rest segment before and after each. That gives 1,944 recordings. For the 12-participant DEAP subset, 100% means all 480 trials in that subset.

For DREAMER release `1.0.2`, the loader stores two recordings per trial. The 23 participants completed 18 trials each, giving 414 baselines and 414 stimulus recordings.

## Inventory query

```{ .sql .copy }
""" + status_sql.read_text().rstrip() + "\n```\n")
for name in ["brain_db_erd.pdf","brain_db_erd.png","brain_db_erd.tex","performance-note.pdf","pilot/performance.csv","pilot/performance.tex"]:
    (guide/name).parent.mkdir(exist_ok=True)
    shutil.copyfile(root/"docs"/name if name.startswith("brain_db_erd.") else root/"docs/performance"/name,guide/name)

# Use the same published tables as Performance and SELECT performance.
profiles = report_dir / "select" / "profiles"
with (report_dir / "select" / "imports.csv").open(newline="") as stream:
    imports = list(csv.DictReader(stream))
if sorted(r["dataset"] for r in imports) != sorted(names):
    raise ValueError("The profile inventory differs from the dataset list")
gallery = [
    "# Dataset benchmarks",
    intro.split("\n\n")[1],
    "[All 15 profiles (PDF)](benchmarks/benchmarks.pdf) · [Overview image](benchmarks/overview.png) · "
    "[Dataset CSV](select/imports.csv) · [Two-page report](select/report.pdf)",
    dataset_section.strip(),
    "## SELECT performance",
    "These timings cover four database queries after the imports finished. Each query ran "
    "30 times. The results apply to the shared database as a whole.",
    results.split("## Query timings", 1)[1].split("## What the queries return", 1)[0].strip(),
    "[Query definitions and timings](select/index.md) · "
    "[Earlier single-file pilot](benchmarks/pilot.pdf)",
]
dest = guide / "benchmarks"
dest.mkdir(exist_ok=True)
shutil.copyfile(report_dir / "benchmarks" / "benchmarks.pdf", dest / "pilot.pdf")
for filename in ["overview.png", "benchmarks.pdf", *(r["dataset"] + ".png" for r in imports)]:
    shutil.copyfile(profiles / filename, dest / filename)
for row in imports:
    name = row["dataset"]
    scope = row["scope"]
    alt = f"{name}, {scope}, {int(row['recordings']):,} recordings"
    gallery.append(f"## {name}\n\n[![{alt}](benchmarks/{name}.png)](benchmarks/{name}.png)")
page("benchmarks", "\n\n".join(gallery))
