# From brain signals to training data

Use **brain_db** to explore EEG, MEG and ECoG recordings in MariaDB. Select the channels you need, extract a window around each cue and keep the participant and recording behind every example.

[Setup Server/DB](server.md){ .md-button .md-button--primary }
[Setup BrainVis](brainvis.md){ .md-button }
[Setup Python Module](install.md){ .md-button }

## Try one recording

**From your workstation**, [connect to SFU’s MariaDB database with Python](remote.md). Connect to the SFU network or VPN and use your authorized SSH login. The example returns a two-second EEGMMI window and shows how to combine labelled trials from EEGMMI and BCICIV_1 with the same `BrainDB` client.

[Download remote_brain.py](remote_brain.py){ download="remote_brain.py" } · [Run your own queries](remote.md#write-your-own-queries)

**For an offline demo**, [install the Python library](install.md) and run `python3 -m brain_db demo` to work with synthetic signals.

**On the database server**, use the [local Linux socket instructions](install.md#read-a-real-database).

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
