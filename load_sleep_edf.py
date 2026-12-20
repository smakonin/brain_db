import pyedflib

from brain_import.cli import main
from brain_import.model import Event
from brain_import.edf import annotations, edf


def read(path):
    matches = list(path.parent.glob(path.name[:6] + "*-Hypnogram.edf"))
    if len(matches) != 1:
        raise ValueError("Expected one matching hypnogram")
    try:
        with pyedflib.EdfReader(str(matches[0])) as hyp:
            events = list(annotations(hyp))
            start = hyp.getStartdatetime()
    except OSError as err:
        if "Recordingfield" not in str(err):
            raise
        # Some telemetry sidecars have a nonstandard recording field.
        # Compare the two fixed EDF start fields without saving the dates.
        from datetime import datetime
        from mne import read_annotations
        with matches[0].open("rb") as f:
            f.seek(168)
            start = datetime.strptime(f.read(16).decode(), "%d.%m.%y%H.%M.%S")
        ann = read_annotations(matches[0])
        events = [Event(float(t), str(label), duration=float(d))
                  for t, d, label in zip(ann.onset, ann.duration, ann.description)]
    with pyedflib.EdfReader(str(path)) as sig:
        if start != sig.getStartdatetime():
            raise ValueError("PSG and hypnogram clocks differ")
        length = sig.file_duration
    for rec in edf(path, path.name[:5], path.name[5:8], session=path.name[5]):
        rec.companions = tuple(matches)
        for e in events:
            # The SC4362F0 hypnogram includes a late unknown-stage interval.
            # Retain its exact source timing without inventing waveform samples.
            if e.seconds >= length and e.code == "Sleep stage ?":
                rec.details.setdefault("annotations_outside_signal", []).append({
                    "source_code": e.code,
                    "onset_s": e.seconds,
                    "duration_s": e.duration,
                })
                continue
            e.label = e.code
            if e.seconds + (e.duration or 0) > length:
                e.details["extends_past_signal"] = True
            rec.events.append(e)
        yield rec


if __name__ == "__main__":
    main("Sleep-EDF", r"S[CT]\w+-PSG\.edf", read)
