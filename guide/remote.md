# Remote Query

Use the `brain_db` Python library on your Mac or Linux workstation to query SFU’s MariaDB database directly. The script opens an SSH tunnel for you. You do not need to edit the file, set `BRAIN_DATABASE_URL` or install MariaDB on your computer.

[Download remote_brain.py](remote_brain.py){ .md-button .md-button--primary download="remote_brain.py" }
[View the source](https://github.com/smakonin/brain_db/blob/main/examples/remote_brain.py)

## Install the Python packages

If you already installed `brain_db`, activate that environment and [run the example](#run-the-example). No extra Python packages are needed for remote queries.

For a new installation, use **Python 3.11 or later**. You also need **Git** to install the library and **OpenSSH** (`ssh`) for the tunnel. You can check for these command-line tools in Terminal with `git --version` and `ssh -V`.

Activate your existing Python environment. If you need a new one, run these commands first.

```bash
python3 -m venv ~/brain_db_env
source ~/brain_db_env/bin/activate
```

Install the library once in the active environment.

```bash
python3 -m pip install "git+https://github.com/smakonin/brain_db.git"
```

This installs `brain_db` and its four required packages. **SQLAlchemy** and **PyMySQL** connect to MariaDB. **NumPy** and **SciPy** handle signal arrays and resampling.

If you created `~/brain_db_env` above, run `source ~/brain_db_env/bin/activate` whenever you open a new terminal.

## Run the example

1. Connect to the SFU network or VPN.
2. Download **remote_brain.py** using the button above and save it in **Downloads**.
3. In the same Python environment, run these commands.

```bash
cd ~/Downloads
python3 remote_brain.py
```

Enter your **SSH username** for `ensc-mcl-39.engineering.sfu.ca` and follow the SSH prompts. On a first connection, verify the host fingerprint with the server administrator before accepting it.

If your lab account uses **Unix socket authentication**, the SSH login is all you need. When SSH asks for your password, type it in Terminal and press Return. The characters stay hidden as you type. The script uses the same username for MariaDB. There is no separate database password prompt.

### If you have a separate MariaDB password

For a password-based database account, use this command instead.

```bash
python3 remote_brain.py --db-password
```

After SSH connects, enter your MariaDB username and password. You can combine `--db-password` with `--mix`. In your own Python code, use `connect(db_password=True)` for this login method.

## Check the result

You should see the dataset summary from `db.datasets()` followed by this line for the first two seconds of EEGMMI run 04.

```text
EEGMMI run 04, C3/Cz/C4, 128 Hz, µV: (3, 256)
```

The three rows contain 256 samples each. To combine recordings from two datasets, run `python3 remote_brain.py --mix` in the same folder.

## Write your own queries

Save this as `python_file.py` beside `remote_brain.py` and run `python3 python_file.py`. The helper returns a regular `BrainDB` client. Keep your queries in the same `with` block to reuse one session.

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
python3 remote_brain.py --mix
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

- **Missing Linux socket or error 2003**. The old path `/run/mysqld/mysqld.sock` refers to a file on the database server. The script creates a private temporary socket on your workstation. SSH forwards it to the MariaDB socket on the server by default. With `--db-password`, SSH forwards it to the server’s `127.0.0.1:3306` instead. It ignores `BRAIN_DATABASE_URL`. You do not need a local MariaDB server.
- **SSH login failed**. Check the VPN, hostname and SSH account. If SSH reports that forwarding is prohibited, ask the administrator whether your account allows it.
- **MariaDB access denied**. For the default connection, check that your server login has a matching MariaDB account configured for Unix socket authentication. For `--db-password`, check that your database account accepts connections from the server’s loopback address. Both methods require read permission for the requested data. Never put passwords in the script or send them by email.
