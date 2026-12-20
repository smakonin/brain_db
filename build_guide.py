"""Generate only explicitly approved static documentation inputs."""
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

page("server","# Prepare the server\n\n"+sections[1]+"\n## "+sections[2]+"\n## "+sections[3]+"\n## "+sections[4])
page("schema","# Database structure\n\n[Open the entity relationship diagram](brain_db_erd.pdf)\n\n"+body(7))
page("performance","# Benchmark the import\n\n"+body(8).replace("docs/performance/pilot/","pilot/").replace("(brain_import/metrics.py)", "(https://github.com/smakonin/brain_db/blob/main/brain_import/metrics.py)")+"\n\n[Open the two-file example](performance-note.pdf)")
page("licence","# Software and data rights\n\nThe following MIT licence applies to the software and original documentation. Obtain recordings under each provider’s separate terms.\n\n"+(root/"LICENSE").read_text())
loaders=["# Dataset loaders",body(5),"## Controlled collections",body(6),"## Commands by dataset"]
names=["BCICIV_1","BCICIV_2a","BCICIV_2b","BCICIV_3","BCICIV_4","EEGMMI","CHB-MIT","Sleep-EDF","HGD","OpenBMI","DEAP","SEED","DREAMER","TUEG","TUSZ"]
for i,name in enumerate(names):
    script=next(p for p in root.glob("load_*.py") if '"'+name+'"' in p.read_text())
    command=f"python {script.name}"
    example=command+" --download-only --sample" if i<10 else command+" --limit-files 1"
    loaders.append(f"### {name}\n\nInput directory — datasets/{name}/\n\n```bash\n{command} --help\n{example}\n```")
page("loaders","\n\n".join(loaders))
for name in ["brain_db_erd.pdf","performance-note.pdf","pilot/performance.csv","pilot/performance.tex"]:
    (guide/name).parent.mkdir(exist_ok=True)
    shutil.copyfile(root/"docs"/name if name=="brain_db_erd.pdf" else root/"docs/performance"/name,guide/name)

gallery=["# Dataset benchmarks","[Methods, input files and run data](https://github.com/smakonin/brain_db/tree/main/docs/performance)","[Download the complete PDF](benchmarks/benchmarks.pdf)",
         "The overview compares one primary file per measured dataset. Dashes indicate that there is no measurement yet. Click a profile to open its full-resolution image.",
         "![Comparison of all 15 collections](benchmarks/overview.png)"]
(guide/"benchmarks").mkdir(exist_ok=True)
for name in ["overview.png","benchmarks.pdf",*(n+".png" for n in names)]:
    shutil.copyfile(root/"docs/performance/benchmarks"/name,guide/"benchmarks"/name)
for n in names:
    gallery.append(f"## {n}\n\n[![{n} import benchmark](benchmarks/{n}.png)](benchmarks/{n}.png)")
page("benchmarks","\n\n".join(gallery))
