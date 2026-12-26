# From brain signals to training data

Use **brain_db** to explore EEG, MEG and ECoG recordings in MariaDB. Select the channels you need, extract a window around each cue and keep the participant and recording behind every example.

[Setup Server/DB](server.md){ .md-button .md-button--primary }
[Setup BrainVis](brainvis.md){ .md-button }
[Setup Python Module](install.md){ .md-button }

## Try one recording

**On your workstation** you can read real EEG samples from SFU through BrainVis. Connect to the SFU network or VPN and open the [remote Python example](remote.md). It reads two seconds of EEGMMI run 04 and returns a NumPy array of shape `(3, 256)`. You do not need a local database or a database login.

[Download remote_eeg.py](remote_eeg.py){ download="remote_eeg.py" } · [Run it on your computer](remote.md)

**For an offline demo**, [install the Python library](install.md) and run `python -m brain_db demo` to work with synthetic signals.

**For direct database access**, see [Connect to MariaDB](install.md#read-a-real-database). Only use the Linux socket example on the database server itself.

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
