"""Preserve EDF digital samples, calibration, original rates and duplicate labels."""

import pyedflib

from .units import with_units
from .model import Channel, Event, Recording


def annotations(file):
    for t, d, code in zip(*file.readAnnotations()):
        yield Event(float(t), str(code), duration=float(d) if d >= 0 else None)


def samples(file):
    for i, n in enumerate(file.getNSamples()):
        for start in range(0, int(n), 32768):
            length = min(32768, int(n) - start)
            x = file.readSignal(i, start, length, digital=True)
            if len(x) != length:
                raise ValueError("Short EDF read")
            yield i, x.reshape(-1, 1)


@with_units("EDF")
def edf(path, subject, part, kind=None, **kwargs):
    with path.open("rb") as stream:
        stream.seek(192)
        if stream.read(5) == b"EDF+D":
            raise ValueError("Discontinuous EDF requires explicit segment times")
    with pyedflib.EdfReader(str(path)) as f:
        channels = []
        for i in range(f.signals_in_file):
            h = f.getSignalHeader(i)
            name = h["label"].strip()
            prefix = name.split()[0].upper() if name else ""
            typ = (
                prefix
                if prefix
                in {"EEG", "EOG", "EMG", "ECG", "EKG", "RESP", "TEMP", "EVENT", "VNS"}
                else kind or "MISC"
            )
            if name == "-":
                typ = "MISC"
            span = h["digital_max"] - h["digital_min"]
            unit = h["dimension"] or None
            details = {"prefilter": h["prefilter"]}
            if span == 0 or h["physical_max"] == h["physical_min"]:
                # CHB-MIT uses separator channels with a digital range of [0, 0].
                # Preserve raw samples, but never label counts as calibrated volts.
                if name != "-":
                    raise ValueError(f"Undefined EDF calibration for channel {i}")
                unit, gain, offset = None, 1.0, 0.0
                details["calibration"] = "uncalibrated separator"
            else:
                gain = (h["physical_max"] - h["physical_min"]) / span
                offset = h["physical_min"] - gain * h["digital_min"]
            ch = Channel(
                name or f"unnamed-{i}",
                typ,
                float(h["sample_frequency"]),
                unit,
                gain,
                offset,
                details=details,
            )
            channels.append(ch)
        yield Recording(
            subject, part, channels, samples(f), list(annotations(f)), **kwargs
        )
