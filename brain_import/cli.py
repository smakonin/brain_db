"""Shared options for the individual dataset loaders."""

import argparse
import hashlib
import json
import os
import re
import time
from pathlib import Path

import sqlalchemy as sa

from . import store
from .download import ACCESS, download
from .metrics import Metrics


def ingest(
    engine, dataset, release, paths, reader, key, policy, analyze=False, report=None
):
    if "eeg" in sa.inspect(engine).get_table_names():
        raise ValueError(
            "Legacy layout detected. Select an empty schema for this import."
        )
    store.db.schema.create_all(engine)
    metrics = Metrics(engine, analyze)
    stats = dict(recordings=0, skipped=0, events=0, values=0)
    manifest = hashlib.sha256()
    start = time.monotonic()
    for path in paths:
        hashes = {}
        found = False
        for rec in reader(path):
            found = True
            sources = (path, *rec.companions)
            if sources not in hashes:
                hashes[sources] = store.fingerprint(sources)
                manifest.update(bytes.fromhex(hashes[sources]))
            with engine.begin() as conn:
                result = store.write(
                    conn, dataset, release, rec, hashes[sources], key, policy
                )
            metrics.add(rec, sources, result)
            if result is None:
                stats["skipped"] += 1
            else:
                stats["recordings"] += 1
                for k in ["events", "values"]:
                    stats[k] += result[k]
        if not found:
            raise ValueError("No recordings decoded from matched file")
    stats.update(
        dataset=dataset,
        source_manifest=manifest.hexdigest(),
        seconds=round(time.monotonic() - start, 6),
        primary_files=len(paths),
    )
    metrics.finish(engine, stats, release)
    if report is not None:
        folder, extra = report
        stats.update(extra)
        metrics.save(folder, stats)
    return stats


def main(dataset, pattern, reader):
    os.umask(0o077)
    source = (
        f"Request access at {ACCESS[dataset]} and place authorized files in the input directory."
        if dataset in ACCESS
        else "Use --download-only to fetch the public files without opening a database."
    )
    parser = argparse.ArgumentParser(
        description=f"{dataset} reader. By default, validate local files in temporary SQLite. {source}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples\n"
            "  python %(prog)s --limit-files 1\n"
            "  python %(prog)s --upload --release RELEASE --policy policy.json\n\n"
            "Uploads require BRAIN_DATABASE_URL and a stable BRAIN_SUBJECT_KEY of at least 32 bytes.\n"
            "Use the same key for repeat imports. Keep credentials outside the repository."
        ),
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "datasets" / dataset,
        help=f"input and download directory (default: datasets/{dataset})",
    )
    parser.add_argument(
        "--download", action="store_true", help="fetch the dataset before reading"
    )
    parser.add_argument("--download-only", action="store_true", help="fetch and stop")
    parser.add_argument(
        "--sample", action="store_true", help="download a small subset where supported"
    )
    parser.add_argument("--limit-files", type=int, help="read only the first N matching local files in sorted order")
    parser.add_argument("--release", help="source version or snapshot identifier")
    parser.add_argument("--policy", type=Path, help="JSON with policy metadata")
    parser.add_argument(
        "--upload", action="store_true", help="write to BRAIN_DATABASE_URL"
    )
    parser.add_argument("--stats-dir", type=Path, default=Path("reports"),
                        help="directory for JSON metrics and channel mapping CSVs (default: reports)")
    parser.add_argument(
        "--analyze",
        action="store_true",
        help="refresh MariaDB table estimates after load on dedicated benchmark databases",
    )
    parser.add_argument("--input-file", type=Path, help="test exactly one source file")
    args = parser.parse_args()
    if args.limit_files is not None and args.limit_files < 1:
        parser.error("Use a positive --limit-files value")
    if args.sample and not (args.download or args.download_only):
        parser.error("--sample requires --download or --download-only")
    if args.download_only and args.upload:
        parser.error("Use --download with --upload")
    url = "sqlite:///"
    key = os.urandom(32)
    if args.upload:
        url = os.environ.get("BRAIN_DATABASE_URL")
        key = os.environ.get("BRAIN_SUBJECT_KEY", "").encode()
        if not url or len(key) < 32 or not args.release:
            parser.error(
                "Upload needs --release, BRAIN_DATABASE_URL and a stable BRAIN_SUBJECT_KEY (>=32 bytes)"
            )
    policy = {"access_tier": "restricted"}
    if args.policy:
        supplied = json.loads(args.policy.read_text())
        if not isinstance(supplied, dict) or set(supplied) - {
            "access_tier",
            "dua",
            "licence",
            "retention",
            "deidentification",
            "consent_scope",
        }:
            parser.error("Unexpected policy fields")
        policy.update(supplied)
    download_s = None
    if args.download or args.download_only:
        t = time.monotonic()
        download(dataset, args.data_dir, args.sample)
        download_s = round(time.monotonic() - t, 3)
        if args.download_only:
            return
    paths = sorted(
        p
        for p in args.data_dir.rglob("*")
        if p.is_file() and re.fullmatch(pattern, p.name, re.IGNORECASE)
    )
    if args.input_file:
        if not args.input_file.is_file() or not re.fullmatch(
            pattern, args.input_file.name, re.IGNORECASE
        ):
            parser.error("Invalid --input-file for this reader")
        paths = [args.input_file]
    if not paths:
        parser.error("No matching files. Check --data-dir or use --download.")
    engine = sa.create_engine(url, hide_parameters=True)
    try:
        extra = dict(
            mode="upload" if args.upload else "preview",
            download_s=download_s,
            scope="subset"
            if args.limit_files or args.input_file or args.sample
            else "local-files",
        )
        stats = ingest(
            engine,
            dataset,
            args.release or "preview",
            paths[: args.limit_files],
            reader,
            key,
            policy,
            args.analyze,
            (args.stats_dir, extra),
        )
        print(json.dumps(stats))
    finally:
        engine.dispose()
