# Query SFU’s MariaDB database from Python

Run Python on your Mac or Linux workstation and use the full `brain_db` library to search recordings, read signals and combine datasets. The example opens an SSH tunnel to `ensc-mcl-39.engineering.sfu.ca` and connects to MariaDB on that server. The resulting arrays live in your Python session.

[Download remote_brain.py](remote_brain.py){ .md-button .md-button--primary download="remote_brain.py" }
[View the source](https://github.com/smakonin/brain_db/blob/main/examples/remote_brain.py)

## Run the example

Connect to the SFU network or VPN. You need an SSH login on the server with local forwarding allowed, a MariaDB account with read access to the relevant data, and the [Python library](install.md). If you already installed `brain_db`, use that same Python environment.

In Terminal, change to your project folder. Download the file with the button above or run the first command below. Then run the second command.

```bash
curl -fLO https://makonin.com/brain_db/remote_brain.py
python remote_brain.py
```

1. Enter your **SSH username**. Follow the usual SSH prompts. On a first connection, verify the host fingerprint with the server administrator before accepting it.
2. Enter your **MariaDB username** and **MariaDB password** when prompted. These may differ from your SSH login. The password stays hidden as you type.

The example prints the dataset summary from `db.datasets()`, finds a human EEGMMI run 04 and reads the first two seconds with `db.window()`. Expect `(3, 256)` for C3, Cz and C4 at 128 Hz in microvolts.

## Write your own queries

Save this as `python_file.py` beside `remote_brain.py` and run `python python_file.py`. The helper returns a regular `BrainDB` client. Keep your queries in the same `with` block to reuse one session.

```python
from remote_brain import connect

with connect() as db:
    print(db.datasets())
    runs = db.recordings(datasets="EEGMMI", runs="04", origins="human")
    if not runs:
        raise LookupError("No accessible EEGMMI run 04")
    rid = runs[0]["recording_id"]
    print(db.events(rid, labels=["MI:left", "MI:right"])[:3])
    window = db.window(rid, channels=["C3", "Cz", "C4"],
                       start=0, stop=2, fs=128, unit="uV")
    print(window.data.shape)
```

For other examples in this guide, import `connect` from `remote_brain` and use `with connect() as db:` wherever the example opens `BrainDB()`. The helper calls `BrainDB(url)` with a SQLAlchemy URL for the tunnel. Python closes the client and tunnel when it leaves the block. You can keep using the arrays afterward.

## Combine two datasets

```bash
python remote_brain.py --mix
```

This also selects two human motor imagery cues from EEGMMI run 04 and two from the BCICIV_1 calibration recordings. It takes 0.5 to 2.5 seconds after each cue and returns `(4, 3, 256)`. This small example checks that both datasets contribute. It does not balance the classes.

To change the selection, edit `mixed_epochs()` in the downloaded file. To reuse it in your own program, try the following.

```python
from remote_brain import connect, mixed_epochs

with connect() as db:
    data = mixed_epochs(db)

print(data.X.shape)
print(data.y)
print([row.dataset for row in data.rows])
```

You can also call `db.epochs()` or stream larger selections with `db.batches()`. Check the [recording filters](search.md), [cross-dataset guidance](epochs.md) and [Python API](api.md) before expanding the query. Use only data you are authorized to analyse on your workstation.

## Connection problems

- **Missing Linux socket or error 2003**. The old path `/run/mysqld/mysqld.sock` refers to a file on the database server. This script creates a private temporary socket on your workstation and forwards it to the server’s `127.0.0.1:3306`. It ignores `BRAIN_DATABASE_URL`. You do not need a local MariaDB server.
- **SSH login failed**. Check the VPN, hostname and SSH account. If SSH reports that forwarding is prohibited, ask the administrator whether your account allows it.
- **MariaDB access denied**. Check the database login and ask whether the reader account accepts TCP connections from the server’s loopback address. An account limited to Unix socket authentication requires a different configuration. Never put passwords in the script or send them by email.
