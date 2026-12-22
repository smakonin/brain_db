from .units import with_units
from .model import Event, Recording, named


@with_units("GDF")
def read_gdf(path, eeg_labels, reference):
    import mne

    with mne.io.read_raw_gdf(path, preload=False, verbose="error") as raw:
        hz = float(raw.info["sfreq"])
        n = len(eeg_labels)
        if len(raw.ch_names) != n + 3 or hz != 250:
            raise ValueError("Unexpected Graz GDF channel count or rate")
        channels = named(raw.ch_names[:n], "EEG", hz, "V") + named(
            raw.ch_names[n:], "EOG", hz, "V"
        )
        for ch, name in zip(channels[:n], eeg_labels):
            ch.mapped = name
        codes = {
            "769": "MI:left",
            "770": "MI:right",
            "1023": "artifact",
            "768": "trial_start",
            "32766": "run_start",
        }
        if n == 22:
            codes.update({"771": "MI:feet", "772": "MI:tongue"})
        events = [
            Event(
                float(a["onset"]),
                str(a["description"]),
                codes.get(str(a["description"])),
                float(a["duration"]),
            )
            for a in raw.annotations
        ]
        chunks = (
            (0, raw.get_data(start=i, stop=min(raw.n_times, i + 32768)).T)
            for i in range(0, raw.n_times, 32768)
        )
        yield Recording(
            path.stem[:3],
            path.stem[3:],
            channels,
            chunks,
            events,
            partition="train" if path.stem.endswith("T") else "evaluation",
            session=path.stem[3:-1] or path.stem[-1],
            reference=reference,
            filters="0.5-100 Hz, notch 50 Hz",
            details={"decoder": "MNE physical volts"},
        )
