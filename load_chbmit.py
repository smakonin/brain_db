import re

from brain_import.cli import main
from brain_import.edf import edf
from brain_import.model import Event


def read(path):
    session, run = path.stem.split("_", 1)
    # The three chb17 sessions share one participant and one case summary.
    case = re.sub(r"(?<=\d)[a-z]$", "", session)
    summary = path.with_name(case + "-summary.txt")
    sections = re.split(
        r"File Name:\s*", summary.read_text(errors="replace"), flags=re.IGNORECASE
    )
    section = next(
        (s for s in sections if s.splitlines() and s.splitlines()[0].strip() == path.name),
        None,
    )
    if section is None:
        raise ValueError(f"Recording {path.name} missing from {summary.name}")
    count = int(re.search(r"Number of Seizures in File:\s*(\d+)", section, re.IGNORECASE)[1])
    bounds = [
        int(i)
        for i in re.findall(
            r"Seizure\s*(?:\d+\s*)?(?:Start|End) Time:\s*(\d+)", section, re.IGNORECASE
        )
    ]
    if len(bounds) != count * 2:
        raise ValueError("Inconsistent seizure summary")
    # PhysioNet identifies cases 01 and 21 as the same participant.
    for rec in edf(
        path,
        "chb01" if case == "chb21" else case,
        session + "-" + run,
        "EEG",
        session=session,
        run=run,
        reference="bipolar",
    ):
        rec.companions = (summary,)
        for a, b in zip(bounds[::2], bounds[1::2]):
            rec.events.append(Event(a, "seizure", "seizure", b - a))
        yield rec


if __name__ == "__main__":
    main("CHB-MIT", r"chb\d+[a-z]?_[\w+-]+\.edf", read)
