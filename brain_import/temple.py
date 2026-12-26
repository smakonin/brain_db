import re

from .edf import edf


def montage_name(path):
    return next(
        (d.name for d in path.parents if re.fullmatch(r"\d+_[a-z_]+", d.name)),
        "unknown",
    )


def temple(path):
    m = re.fullmatch(r"([A-Za-z0-9]+)_s(\d+)_t(\d+)", path.stem)
    if not m:
        raise ValueError("Unrecognized Temple filename")
    subject, session, run = m.groups()
    montage = montage_name(path)
    split = next(
        (d.name for d in path.parents if d.name in ("train", "dev", "eval", "test")),
        None,
    )
    # Clinical annotations may contain free text. Only structured seizure labels are imported.
    for rec in edf(
        path,
        subject,
        f"{session}-{run}-{montage}",
        session=session,
        run=run,
        partition=split,
        details={"montage": montage},
    ):
        rec.details["embedded_annotations_omitted"] = len(rec.events)
        rec.events.clear()
        yield rec
