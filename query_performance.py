"""Measure read-only SELECTs after all planned imports have completed.

Requires a reviewed CSV of expected dataset,release,recordings counts. Records
timings and aggregate sizes only. A different catalogue fails before timing.
"""

import argparse
import csv
import math
import os
import time
from pathlib import Path
from statistics import median

import sqlalchemy as sa

CATALOGUE = """
SELECT d.acronym, dr.version, COUNT(*) AS recordings
FROM dataset d JOIN dataset_release dr USING (dataset_id)
JOIN recording r USING (release_id)
GROUP BY d.acronym, dr.version ORDER BY d.acronym, dr.version
"""
QUERIES = {
    "catalogue": CATALOGUE,
    "high_density": """
        SELECT r.recording_id, COUNT(*) AS channels
        FROM recording r JOIN channel c USING (recording_id)
        WHERE c.channel_type = 'EEG' AND c.fs_hz >= 128
        GROUP BY r.recording_id HAVING COUNT(*) >= 64
        ORDER BY r.recording_id""",
    "events": """
        SELECT d.acronym, dr.version, a.label, COUNT(*) AS events
        FROM dataset d JOIN dataset_release dr USING (dataset_id)
        JOIN recording r USING (release_id)
        JOIN annotation e USING (recording_id)
        LEFT JOIN action a USING (action_id)
        GROUP BY d.acronym, dr.version, a.label
        ORDER BY d.acronym, dr.version, a.label""",
    "signal_blocks": """
        SELECT ordinal, first_sample, n_samples, dtype, payload
        FROM signal_block
        WHERE recording_id = :rid AND ordinal IN (0,1,2)
          AND first_sample < 32768 AND first_sample + n_samples > 0
        ORDER BY ordinal, first_sample""",
}


def read_expected(path):
    expected = {}
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["dataset"], row["release"]
            count = int(row["recordings"])
            if key in expected or not all(key) or count < 1:
                raise ValueError("Expect one positive count per dataset and release")
            expected[key] = count
    if not expected:
        raise ValueError("Expected catalogue is empty")
    return expected


def measure(conn, expected, repeats, timings=None):
    """Fetch each result in full. Optionally retain each measured duration."""
    actual = {(d, v): n for d, v, n in conn.execute(sa.text(CATALOGUE))}
    if actual != expected:
        raise ValueError(
            "Catalogue differs from the expected releases or counts. Timing cancelled."
        )
    # Use the same deterministic three-channel slice for every trial.
    rid = conn.scalar(
        sa.text("""
        SELECT MIN(recording_id) FROM (
            SELECT recording_id FROM channel
            WHERE ordinal IN (0,1,2) AND channel_type='EEG' AND n_samples >= 32768
            GROUP BY recording_id HAVING COUNT(*)=3
        ) eligible""")
    )
    if rid is None:
        raise ValueError("No eligible EEG recording for the signal query")
    summaries = []
    for name, sql in QUERIES.items():
        stmt = sa.text(sql)
        parameters = {"rid": rid} if name == "signal_blocks" else {}
        times = []
        baseline = None
        for i in range(repeats + 1):
            start = time.perf_counter_ns()
            rows = conn.execute(stmt, parameters).all()
            elapsed_ns = time.perf_counter_ns() - start
            if not i:
                baseline = len(rows)
            else:
                if len(rows) != baseline:
                    raise RuntimeError("Result size changed during measurement")
                times.append(elapsed_ns / 1e6)
                if timings is not None:
                    timings.append({"query": name, "trial": i, "elapsed_ns": elapsed_ns})
        payload = (
            sum(len(row.payload) for row in rows) if name == "signal_blocks" else 0
        )
        if name == "signal_blocks" and (
            not payload or {r.ordinal for r in rows} != {0, 1, 2}
        ):
            raise ValueError("Incomplete signal selection")
        summaries.append(
            {
                "query": name,
                "releases": len(actual),
                "recordings": sum(actual.values()),
                "rows": baseline,
                "payload_bytes": payload,
                "trials": repeats,
                "min_ms": round(min(times), 4),
                "median_ms": round(median(times), 4),
                "p95_ms": round(sorted(times)[math.ceil(0.95 * repeats) - 1], 4),
                "max_ms": round(max(times), 4),
            }
        )
    return summaries


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--expected", type=Path, required=True, help="reviewed CSV inventory"
    )
    parser.add_argument("--output", type=Path, required=True, help="new summary CSV")
    parser.add_argument(
        "--timings", type=Path,
        help="optional new CSV of per-trial nanoseconds, excluding warm-ups",
    )
    parser.add_argument(
        "--trials", type=int, default=30, help="measured repetitions per SELECT"
    )
    args = parser.parse_args()
    if args.trials < 1 or args.output.exists():
        parser.error("Choose positive trials and a new output file")
    if args.timings and (
        args.timings.exists() or args.output.resolve() == args.timings.resolve()
    ):
        parser.error("Choose a new timings file distinct from the summary")
    if not os.environ.get("BRAIN_DATABASE_URL"):
        parser.error(
            "Set BRAIN_DATABASE_URL to an authorized read-only database connection"
        )
    expected = read_expected(args.expected)
    timings = [] if args.timings else None
    engine = sa.create_engine(os.environ["BRAIN_DATABASE_URL"], hide_parameters=True)
    try:
        with engine.connect() as conn:
            if conn.dialect.name not in ("mysql", "mariadb"):
                parser.error("Use the populated MariaDB service")
            conn.exec_driver_sql("START TRANSACTION READ ONLY")
            results = measure(conn, expected, args.trials, timings)
            conn.rollback()
    finally:
        engine.dispose()
    write_csv(args.output, results)
    if args.timings:
        write_csv(args.timings, timings)


if __name__ == "__main__":
    main()
