# Slice signals by time and channel

## Read an interval

```python
from brain_db import BrainDB

with BrainDB() as db:
    rid = db.recordings(datasets="EEGMMI", runs="04")[0]["recording_id"]
    w = db.window(rid, channels=["C4", "C3"], start=0.5, stop=3.5,
                  fs=160, unit="uV")
    print(w.channels, w.units, w.data.shape)   # two rows, 480 samples
    left_motor = w.data[1]
```

Start and stop are seconds relative to the recording, rounded to the native sample grid. The stop sample is excluded. The reader decompresses only overlapping blocks. The channel order follows your request.

## Handle duplicate labels and mixed sampling rates

`db.channels(rid)` returns each ordinal, original label, normalized label, rate, channel type, physical unit, gain and offset. A repeated label such as a bipolar pair in CHB-MIT must be selected by ordinal. For example, `channels=[0, 3]` selects the first and fourth stored channels.

If rates differ, specify a target `fs`. Each channel is calibrated and independently resampled with a polyphase low-pass filter. The filter is applied to each window, so edge effects can matter. Extract a longer interval and trim it when boundaries matter. Upsampling cannot restore lost frequencies.

## Inspect unit provenance

Use `unit=None` to inspect calibrated native values, including channels with an uncertain scale. The three provenance fields are available from `db.channels(rid)` and travel with every window in the requested channel order.

```python
with BrainDB() as db:
    w = db.window(rid, channels=[0, 1], start=0, stop=1, unit=None)
    for name, output, p in zip(w.channels, w.units, w.unit_provenance):
        print(name, output, p.unit, p.unit_confidence, p.unit_source, p.unit_reference)
```

`p.unit` always records the native label. For example, requesting `unit="uV"` on a verified GDF channel returns µV in the array while the provenance retains V. An explicit unit requires **verified** evidence and compatible units. An inferred label or unknown scale raises `ValueError` even for a matching target. Older schemas remain readable with unknown confidence until an administrator runs the [metadata migration](server.md#existing-14-table-installation).

## Align a window to one event

```python
with BrainDB() as db:
    cue = db.events(rid, labels="MI:left")[0]
    t = cue["onset_s"]
    response = db.window(rid, channels=["C3", "C4"], start=t, stop=t+2)
```

Use [epochs](epochs.md) to repeat this operation across many events.
