"""Preserve TUEG recordings whose session folders share a numeric ID."""

from collections import Counter
from functools import partial

from brain_import import tuh_download
from brain_import.cli import main
from brain_import.temple import montage_name, temple


def release_reader(paths):
    """Assign variants in release path order before limiting or splitting work."""
    counts = Counter()
    variants = {}
    for path in sorted(paths):
        key = (path.stem, montage_name(path))
        counts[key] += 1
        if counts[key] > 1:
            variants[path] = counts[key]
    return partial(read, variants=variants)


def read(path, *, variants=None):
    number = 1
    if variants is not None:
        number = variants.get(path, 1)
    elif len(path.parents) >= 3 and montage_name(path) == path.parent.name != "unknown":
        # A single-file read still needs the rank among sibling session folders.
        siblings = path.parents[2].glob(f"*/{path.parent.name}/{path.name}")
        number += sum(
            1 for p in siblings if p < path and tuh_download.PARTIAL not in p.parts and p.is_file()
        )
    for rec in temple(path):
        if number > 1:
            rec.part += f"-variant{number}"
            rec.details.update(
                source_variant=number,
                variant_basis="duplicate session and run in distinct session folders",
            )
        yield rec


if __name__ == "__main__":
    main("TUEG", r"\w+_s\d+_t\d+\.edf", read, remote=tuh_download,
         prepare_reader=release_reader)
