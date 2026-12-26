# Find recordings and labels

On an SFU workstation, use [the remote connection helper](remote.md#write-your-own-queries) and replace `with BrainDB() as db:` below with `with connect() as db:`. The queries inside the block are the same.

## Connect with a read-only account

The database administrator can provision a dedicated local Linux account called `brain_reader` and run the following as an administrator in MariaDB. Adapt the permissions to the approved projects. This example exposes all tables in one approved database, including policy and audit information.

```sql
CREATE USER 'brain_reader'@'localhost' IDENTIFIED VIA unix_socket;
GRANT SELECT ON `brain\_db`.* TO 'brain_reader'@'localhost';
```

Use the [connection example](install.md#read-a-real-database) in a shell running as that Linux user. Keep credentials outside source code and notebooks. Passing an existing SQLAlchemy Engine to `BrainDB(engine)` also works. The caller owns that engine.

## Browse the catalogue

```python
from brain_db import BrainDB

with BrainDB() as db:
    for entry in db.datasets():
        print(entry)
    runs = db.recordings(datasets="EEGMMI", runs=["04", "08", "12"],
                         origins="human")
    if not runs:
        raise LookupError("Import EEGMMI imagery runs first")
    rid = runs[0]["recording_id"]
    print(runs[0])
    print(db.channels(rid)[:3])
    print(db.events(rid, labels=["MI:left", "MI:right"])[:3])
```

## Filter vocabulary

| Parameter | Example | Meaning |
|---|---|---|
| datasets | `["EEGMMI", "BCICIV_1"]` | Stored dataset acronyms |
| releases | `"1.0.0"` | Exact imported version strings |
| subjects | `[2, 5]` | Local surrogate IDs, independent of the original participant codes |
| sessions, runs | `runs="04"` | Stored codes, including leading zeroes |
| partitions | `"calib"` | Original recording partition, independent of experimental folds |
| origins | `"human"` | Exclude synthetic and unknown cases |
| ids | `[1, 2]` | Exact recording identifiers |

Values within a filter are alternatives. Different filters must all match. Check which releases are installed before combining recordings. Multiple releases can contain the same signal. Choose one release of each source to avoid duplicates.
