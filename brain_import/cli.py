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
from .access import default_policy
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
    columns = {c["name"] for c in sa.inspect(engine).get_columns("channel")}
    if not {"unit_source", "unit_confidence", "unit_reference"} <= columns:
        raise ValueError("Run migrate_units.py as a schema administrator before importing.")
    metrics = Metrics(engine, analyze)
    stats = dict(recordings=0, skipped=0, events=0, values=0,
                 compressed_signal_bytes=0, uncompressed_signal_bytes=0)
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
                for k in ["events", "values", "compressed_signal_bytes", "uncompressed_signal_bytes"]:
                    stats[k] += result[k]
        if not found:
            raise ValueError("No recordings decoded from matched file")
    raw = stats["uncompressed_signal_bytes"]
    compressed = stats["compressed_signal_bytes"]
    stats.update(
        dataset=dataset,
        compression_ratio=raw / compressed if compressed else None,
        storage_savings_pct=100 * (raw - compressed) / raw if raw else None,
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


def main(dataset, pattern, reader, *, subset_download=None, remote=None, prepare_reader=None):
    os.umask(0o077)
    source = (
        f"Request access at {ACCESS[dataset]} and place authorized files in the input directory."
        if dataset in ACCESS
        else "Use --download-only to fetch the public files without opening a database."
    )
    if remote:
        source = f"After Temple confirms access, run --check-access. Details: {ACCESS[dataset]}"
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
    if remote:
        remote.options(parser, dataset)
    if subset_download:
        parser.add_argument(
            "--kaggle-subset", action="store_true",
            help="select the 12-file DEAP mirror only if authorized (licence unknown)",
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
    tier = default_policy(dataset)["access_tier"]
    parser.add_argument(
        "--policy", type=Path,
        help=f"Override the access tier and add usage terms (default {tier})",
    )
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
    if remote:
        remote.configure(parser, args, dataset)
        if args.check_access or args.estimate:
            remote.transfer(dataset, args)
            return
    subset = subset_download and args.kaggle_subset
    if subset:
        if args.sample:
            parser.error("The Kaggle mirror comes as a single 12-file archive")
        if args.input_file:
            parser.error("Omit --input-file when selecting the complete Kaggle subset")
        if args.upload and args.release != "kaggle-harshilgupta28-v1-subset":
            parser.error("Use --release kaggle-harshilgupta28-v1-subset for this partial mirror")
        args.data_dir = args.data_dir / "kaggle-harshilgupta28-v1-subset"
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
    policy = default_policy(dataset)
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
        if remote:
            remote.transfer(dataset, args)
        elif subset:
            subset_download(args.data_dir)
        else:
            download(dataset, args.data_dir, args.sample)
        download_s = round(time.monotonic() - t, 3)
        if args.download_only:
            return
    paths = sorted(
        p
        for p in args.data_dir.rglob("*")
        if p.is_file() and re.fullmatch(pattern, p.name, re.IGNORECASE)
        and (not remote or remote.PARTIAL not in p.parts)
        and (subset or "kaggle-harshilgupta28-v1-subset" not in p.relative_to(args.data_dir).parts)
    )
    if prepare_reader is not None and not args.input_file:
        reader = prepare_reader(paths)
    if args.input_file:
        if (
            (remote and remote.PARTIAL in args.input_file.parts)
            or not args.input_file.is_file()
            or not re.fullmatch(pattern, args.input_file.name, re.IGNORECASE)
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
            if args.limit_files or args.input_file or args.sample or subset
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
