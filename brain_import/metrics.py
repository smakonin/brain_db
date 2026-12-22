"""Aggregate instrumentation. No participant IDs, paths, host names or credentials."""

import csv
import json
import platform
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path

import sqlalchemy as sa

from .schema import schema

QUERY = """SELECT a.label, COUNT(*) AS event_count
FROM dataset d
JOIN dataset_release dr ON dr.dataset_id=d.dataset_id
JOIN recording r ON r.release_id=dr.release_id
JOIN annotation e ON e.recording_id=r.recording_id
LEFT JOIN action a ON a.action_id=e.action_id
WHERE d.acronym=:dataset AND dr.version=:release
GROUP BY a.label ORDER BY a.label"""


def sizes(conn, analyze=False):
    if conn.dialect.name == "sqlite":
        return (
            conn.scalar(sa.text("PRAGMA page_size"))
            * conn.scalar(sa.text("PRAGMA page_count")),
            None,
        )
    if analyze:
        conn.exec_driver_sql(
            "ANALYZE TABLE "
            + ",".join("`" + name + "`" for name in sorted(schema.tables))
        ).all()
    rows = conn.execute(
        sa.text("""SELECT TABLE_NAME, DATA_LENGTH, INDEX_LENGTH
        FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE()""")
    )
    pairs = [(int(d or 0), int(i or 0)) for name, d, i in rows if name in schema.tables]
    return tuple(map(sum, zip(*pairs))) if pairs else (0, 0)


class Metrics:
    def __init__(self, engine, analyze=False):
        self.analyze = analyze
        self.maps = set()
        self.widths = []
        self.subjects = set()
        self.files = set()
        self.durations = []
        self.rates = set()
        with engine.connect() as c:
            self.before = sizes(c)
            self.engine = engine.dialect.name
            self.version = c.scalar(
                sa.text(
                    "SELECT sqlite_version()"
                    if self.engine == "sqlite"
                    else "SELECT VERSION()"
                )
            )
            self.initial = c.scalar(sa.text("SELECT COUNT(*) FROM recording"))

    def add(self, rec, files, result):
        self.subjects.add(rec.subject)
        self.files.update(files)
        self.widths.append(len(rec.channels))
        for i, ch in enumerate(rec.channels):
            self.maps.add(
                (
                    i,
                    ch.name,
                    ch.mapped or ch.name,
                    ch.kind,
                    ch.hz,
                    ch.unit or "",
                    ch.unit_source,
                    ch.unit_confidence,
                    ch.unit_reference or "",
                    ch.gain,
                    ch.offset,
                )
            )
            self.rates.add(ch.hz)
        if result:
            self.durations.append(result["duration"])

    def finish(self, engine, stats, release):
        with engine.connect() as c:
            after = sizes(c, self.analyze)
            q = sa.text(QUERY)
            ms = []
            rows = []
            # Historical single-file pilot only. Routine imports never time SELECTs.
            for _ in range(5 if self.analyze else 0):
                start = time.perf_counter()
                rows = c.execute(
                    q, {"dataset": stats["dataset"], "release": release}
                ).all()
                ms.append((time.perf_counter() - start) * 1000)
        stats.update(
            release=release,
            engine=self.engine,
            server_version=self.version,
            python=platform.python_version(),
            created_utc=datetime.now(UTC).isoformat(),
            subject_codes=len(self.subjects),
            input_files=len(self.files),
            source_bytes=sum(p.stat().st_size for p in self.files),
            min_channels=min(self.widths),
            max_channels=max(self.widths),
            rates_hz=sorted(self.rates),
            duration_s=round(sum(self.durations), 4),
            values_per_s=round(stats["values"] / stats["seconds"])
            if stats["seconds"]
            else None,
            initial_recordings=self.initial,
            data_bytes=after[0],
            index_bytes=after[1],
            allocated_bytes=sum(i or 0 for i in after),
            analyzed=self.analyze,
            growth_bytes=sum(i or 0 for i in after) - sum(i or 0 for i in self.before),
            query_ms=round(statistics.median(ms), 4) if ms else None,
            query_trials_ms=ms,
            query_result=[{"label": k, "count": v} for k, v in rows],
        )

    def save(self, folder, stats):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        stem = (
            stats["dataset"]
            + "-"
            + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        )
        with (folder / (stem + "-channels.csv")).open("w", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(
                [
                    "ordinal",
                    "original",
                    "mapped",
                    "type",
                    "fs_hz",
                    "unit",
                    "unit_source",
                    "unit_confidence",
                    "unit_reference",
                    "gain",
                    "offset",
                ]
            )
            writer.writerows(sorted(self.maps))
        (folder / (stem + ".json")).write_text(json.dumps(stats, indent=2) + "\n")
