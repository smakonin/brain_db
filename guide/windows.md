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

Omit `unit` to keep the source physical unit per channel. Request `"uV"` for compatible voltage channels. The library rejects an unknown or incompatible conversion. Do not apply a voltage unit to MEG, respiration or finger-flexion signals.

## Align a window to one event

```python
with BrainDB() as db:
    cue = db.events(rid, labels="MI:left")[0]
    t = cue["onset_s"]
    response = db.window(rid, channels=["C3", "C4"], start=t, stop=t+2)
```

Use [epochs](epochs.md) to repeat this operation across many events.
