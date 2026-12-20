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
    companions = (summary,)
    if section is None:
        # Case 24 lists only files with seizures. Verify both publisher indexes
        # before admitting an unlisted recording without seizure intervals.
        root = path.parent.parent
        inventory = root / "RECORDS"
        positives = root / "RECORDS-WITH-SEIZURES"
        key = path.relative_to(root).as_posix()
        if (case != "chb24" or key not in inventory.read_text().splitlines()
                or key in positives.read_text().splitlines()
                or path.with_suffix(".edf.seizures").exists()):
            raise ValueError(f"Recording {path.name} missing from {summary.name}")
        companions = (summary, inventory, positives)
        count = 0
    else:
        count = int(re.search(r"Number of Seizures in File:\s*(\d+)", section, re.IGNORECASE)[1])
    bounds = [
        int(i)
        for i in re.findall(
            r"Seizure\s*(?:\d+\s*)?(?:Start|End) Time:\s*(\d+)", section or "", re.IGNORECASE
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
        rec.companions = companions
        if section is None:
            rec.details["seizure_annotation"] = "absent from RECORDS-WITH-SEIZURES"
        for a, b in zip(bounds[::2], bounds[1::2]):
            rec.events.append(Event(a, "seizure", "seizure", b - a))
        yield rec


if __name__ == "__main__":
    main("CHB-MIT", r"chb\d+[a-z]?_[\w+-]+\.edf", read)
