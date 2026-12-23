# From brain signals to training data

Use **brain_db** to explore EEG, MEG and ECoG recordings in MariaDB. Select the channels you need, extract a window around each cue and keep the participant and recording behind every example.

[Setup Server/DB](server.md){ .md-button .md-button--primary }
[Setup BrainVis](brainvis.md){ .md-button }
[Setup Python Module](install.md){ .md-button }

## Try one recording

Install the Python package with Python 3.11 or later. The command installs directly from GitHub.

```bash
python -m pip install "git+https://github.com/smakonin/brain_db.git"
python -m brain_db demo
```

The demo runs in memory with synthetic data. For real recordings, follow the [database connection guide](https://makonin.com/brain_db/search/) to set **BRAIN_DATABASE_URL** to your authorized SQLAlchemy connection. For example, a local reader account authenticated through a Unix socket can use the following.

```bash
export BRAIN_DATABASE_URL='mysql+pymysql://brain_reader@localhost/brain_db?unix_socket=/run/mysqld/mysqld.sock'
```

This example uses the [EEGMMI sample](loaders.md#eegmmi). A fresh installation needs at least one imported recording.

```python
from brain_db import BrainDB

with BrainDB() as db:
    print(db.datasets())
    run = db.recordings(datasets="EEGMMI", runs="04")[0]
    window = db.window(run["recording_id"], channels=["C3", "Cz", "C4"],
                       start=0, stop=2, fs=128, unit="uV")
    print(window.data.shape)  # (3, 256)
```

## Choose a task

| I want to… | Start with |
|---|---|
| Browse a scan and play its annotations | [Run BrainVis](brainvis.md) |
| Find subjects, releases or sessions | [Recording filters](search.md) |
| Get a few seconds of calibrated data | [Time and channel slicing](windows.md) |
| Combine motor imagery from two corpora | [Cross-dataset epochs](epochs.md) |
| Prepare arrays for classifiers or neural networks | [Training and testing](training.md) |
| Look up what a table or field means | [Database tables](tables.md) |
| See how the tables connect | [Database structure and ERD](schema.md) |
| Download recordings or inspect import speed | [Loader directory](loaders.md) and [Dataset benchmarks](benchmarks.md) |
| Check database query speed | [Database performance](performance.md#query-performance) |

Use the search box to look up a method such as **iter_epochs**, a channel such as **C3**, or a dataset such as **Sleep-EDF**. In Python, use `help(BrainDB)` or `help(BrainDB.window)`. Each loader accepts `--help`.

!!! note "Data access"
    The library reads an existing database. The public repository contains code and documentation. Your data provider determines what you can access, combine and share.
