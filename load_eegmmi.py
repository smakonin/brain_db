from brain_import.cli import main
from brain_import.edf import edf


def read(path):
    subject, run = path.stem.upper().split("R")
    n = int(run)
    if n not in range(1, 15):
        raise ValueError("Invalid EEGMMI run")
    for rec in edf(path, subject, run, "EEG", run=run):
        if len(rec.channels) != 64:
            raise ValueError("Expected 64 EEG channels")
        for ch in rec.channels:
            ch.mapped = (
                ch.name.rstrip(".").upper().replace("Z", "z").replace("FP", "Fp")
            )
        labels = {"T0": "rest"}
        if n > 2:
            action = "MI" if n % 2 == 0 else "execution"
            a, b = (
                ("left", "right")
                if n in {3, 4, 7, 8, 11, 12}
                else ("both_hands", "feet")
            )
            labels.update(T1=f"{action}:{a}", T2=f"{action}:{b}")
        else:
            rec.details["baseline"] = "eyes_open" if n == 1 else "eyes_closed"
        for e in rec.events:
            e.label = labels.get(e.code)
        yield rec


if __name__ == "__main__":
    main("EEGMMI", r"S\d{3}R\d{2}\.edf", read)
