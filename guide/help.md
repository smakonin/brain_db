# Troubleshooting

## Python cannot connect to MySQL on localhost

If PyMySQL reports error 2003 with `[Errno 2] No such file or directory`, check the socket path in your connection settings. The Linux example looks for `/run/mysqld/mysqld.sock` on the computer running Python. On a Mac, `localhost` means the Mac itself.

On your workstation, use the [remote BrainDB example](remote.md). It creates its own socket for an SSH tunnel to SFU and passes the connection directly to `BrainDB`. Your previous `BRAIN_DATABASE_URL` setting is ignored.

## My query returned no recordings

Call `db.datasets()` and inspect `db.recordings()` before adding filters. Check release names, two-digit run codes and partitions. An evaluation file can have no known events. The default epoch origin excludes synthetic recordings.

## I get a missing or ambiguous channel error

Print `db.channels(rid)` and inspect original and mapped labels. Duplicated channel labels require zero-based ordinals. A bipolar derivation is a distinct measurement. Do not substitute a similarly named electrode.

## My window is outside the recording

Inspect the event onset and the duration of each selected channel, given by `n_samples / fs_hz`. Reduce the interval or explicitly skip incomplete epochs. Record exclusions by class.

## I see access denied or an unknown table

Check the account and socket with `mariadb brain_db -e "SELECT CURRENT_USER(); SHOW TABLES;"`. An administrator installs the schema and grants access. A read-only user cannot import files. Do not expose administrator credentials to an analysis notebook.

## My download stopped

Rerun the same download-only command. Files that have finished are reused. A partially transferred file is restarted. Check free disk space and the provider's access conditions. An approved access agreement for a controlled dataset must be obtained separately.

## My import was skipped

A recording with the same key, release, subject and part already exists. An unchanged input is safe to repeat. A changed file or use policy requires review. Avoid changing the pseudonymization key on a retry.

## Can I train on all subjects in a batch?

Keep test participants outside every fitting step, including feature selection and normalization. Inspect missing classes and group counts. See [training and testing](training.md).

## How do I get help in Python?

```python
from brain_db import BrainDB, Epochs
help(BrainDB)
help(BrainDB.iter_epochs)
help(Epochs.split)
```
