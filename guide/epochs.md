# Mix datasets and build epochs

An epoch is a fixed-length window aligned to an annotation. Here the task is imagined left versus right hand movement. Load the human calibration cases in BCIC IV-1 and the unilateral imagery runs in EEGMMI.

```python
from brain_db import BrainDB

selection = dict(
    datasets=["EEGMMI", "BCICIV_1"],
    labels=["MI:left", "MI:right"],
    channels=["C3", "Cz", "C4"],
    tmin=0.5, tmax=3.5, fs=160, unit="uV",
)
with BrainDB() as db:
    data = db.epochs(**selection)
    print(data.X.shape)  # (examples, 3, 480)
    print(data.y[:5], data.groups[:5])
    print(data.rows[0].dataset, data.rows[0].onset)
```

Labels select named actions. Unknown codes are excluded. `origins="human"` is the epoch default. Review `db.events` before deciding that two codes represent the same task. If two source labels have equivalent meanings, include both in `labels` and explicitly supply `label_map`. Mapping is applied after selection.

## Verify comparability

- `data.unit_provenance[i][j]` identifies the native unit and evidence for epoch i, channel j. Epoch extraction defaults to verified voltage channels in µV. Use `unit=None` to inspect uncertain signals separately. Matching inferred labels or blank units do not establish a common scale.
- Compare references, electrode positions, filters, signal quality and sensor types. Equal channel labels and arrays of the same shape do not guarantee comparable measurements.
- Filtering by left and right events alone can include a participant who performed only one of these two tasks. Inspect class counts per subject.
- Confirm the requested window fits the protocol. It is aligned to onset and may extend past an annotation's duration. Out-of-recording bounds raise an error. Use `bounds="skip"` only after examining what would be lost.
- EEGMMI T1 and T2 change meaning across runs. The importer distinguishes imagery from execution. BCIC IV-1 evaluation files without markers supply no known labels.

## Stream larger selections

```python
with BrainDB() as db:
    for batch in db.batches(32, **selection):
        print(batch.X.shape, batch.y.shape)
```

Batches preserve recording order and include the final short batch. `iter_epochs` yields single examples. Decide train and test participants before creating streams. Never split each batch independently.
