# Install and run the Python library

Use Python 3.11 or later and Git. You can import `brain_db` in any script, notebook or application that uses the Python environment where you installed it. You can try the library offline without MariaDB, credentials or EEG files.

To query SFU’s database from a Mac or Linux workstation, install the library below and follow the [remote BrainDB example](remote.md). You will need your own SSH and MariaDB accounts.

## Install once per environment

Choose your existing project environment or create one. On macOS and Linux, open a terminal in your project directory and run the following.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install "git+https://github.com/smakonin/brain_db.git"
```

On Windows in PowerShell, you can call the environment's interpreter directly.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "git+https://github.com/smakonin/brain_db.git"
.\.venv\Scripts\python.exe -m brain_db demo
```

Use that same interpreter for the examples below. If your terminal already has an active environment, skip the environment creation and activation commands.

## Run the offline demo

```bash
python -m brain_db --version
python -m brain_db --help
python -m brain_db demo
```

The demo creates synthetic signals for two fictional participants in memory. It ignores any configured server. It extracts a two-second window at 128 Hz for each of four cues.

```text
Synthetic EEG in memory, 128 Hz, C3 / Cz / C4
Epochs × channels × samples: (4, 3, 256)
Labels: left, right, left, right
```

The installed command `brain-db demo` does the same thing. Use `python -m brain_db` to select a specific interpreter or if the scripts directory is outside your PATH.

## Write your first script

Save this as `try_brain.py` in any directory. Avoid naming it `brain_db.py` because that can hide the installed package.

```python
from brain_db import BrainDB

with BrainDB.demo() as db:
    print(db.datasets())
    run = db.recordings()[0]
    window = db.window(
        run["recording_id"], channels=["C3", "Cz", "C4"],
        start=0, stop=2, fs=128, unit="uV",
    )
    print(window.data.shape)  # (3, 256)
```

Run `python try_brain.py`. The array contains three rows of 256 samples. Closing the context releases the in-memory database. If you use `db.epochs()` on the demo, specify `origins="synthetic"` because the default selection includes human recordings only.

## Read a real database

From a workstation, use [BrainDB over SSH](remote.md). The following instructions are for Python running on the Linux database server itself. Follow the [reader account instructions](search.md) if you manage the server. With a local Linux reader account using Unix socket authentication, run the following in the same shell.

```bash
export BRAIN_DATABASE_URL='mysql+pymysql://brain_reader@localhost/brain_db?unix_socket=/run/mysqld/mysqld.sock'
python -m brain_db datasets
```

The command lists dataset names, releases, participant counts and recording counts. The socket example runs on the database host. If you work remotely, use the connection settings approved by your administrator. Keep credentials out of scripts and version control.

For the [EEGMMI sample](loaders.md#eegmmi), use the following after importing run 04.

```python
from brain_db import BrainDB

with BrainDB() as db:
    print(db.datasets())
    run = db.recordings(datasets="EEGMMI", runs="04")[0]
    window = db.window(run["recording_id"], channels=["C3", "Cz", "C4"],
                       start=0, stop=2, fs=128, unit="uV")
    print(window.data.shape)  # (3, 256)
```

For other recordings, check that the requested channels exist with `db.channels(recording_id)` before selecting a window. [Find recordings](search.md), [slice signals](windows.md) or [combine datasets](epochs.md).

## Use a notebook or IDE

Select the same environment in the IDE or notebook kernel. In Jupyter you can install in the current kernel with the following command. Restart the kernel after installation.

```python
%pip install "git+https://github.com/smakonin/brain_db.git"
```

## Troubleshoot and upgrade

- For `ModuleNotFoundError`, check `python -m pip show brain-db` and `python -c "import sys; print(sys.executable)"`. Select that interpreter in the editor. In a new shell activate the environment again.
- For interactive documentation, run `python -m pydoc brain_db.BrainDB` or use `help(BrainDB.window)` after importing the class. See the [API reference](api.md).
- To update from GitHub, run `python -m pip install --upgrade "git+https://github.com/smakonin/brain_db.git"`. For reproducibility, append `@COMMIT` to the Git URL using the actual commit hash.
- For development, clone the repository and run `python -m pip install -e ".[readers,test]"` at its root. The individual downloader and uploader scripts live in that checkout. See [Install and load](server.md) for database creation and [all 15 loaders](loaders.md) for data import.
