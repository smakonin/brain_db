"""Preview or apply the additive channel metadata upgrade on MariaDB."""

import argparse
import os

import sqlalchemy as sa
from sqlalchemy.schema import CreateColumn

from brain_import import schema as db
from brain_import.access import PUBLIC_RELEASES
from brain_import.units import OPENBMI_DATASET, OPENBMI_UNITS, evidence

FIELDS = ("unit_source", "unit_confidence", "unit_reference")
RELEASES = {**PUBLIC_RELEASES, "DREAMER": "1.0.2", "DEAP": "kaggle-harshilgupta28-v1-subset"}


def upgrade(conn, apply):
    """MariaDB DDL implicitly commits. Resume a partial upgrade without dropping columns."""
    inspector = sa.inspect(conn)
    columns = {c["name"] for c in inspector.get_columns("channel")}
    if set(db.channel.c.keys()) - set(FIELDS) - columns:
        raise ValueError("Unexpected channel schema")
    clauses = []
    after = "unit"
    for name in FIELDS:
        if name not in columns:
            definition = CreateColumn(db.channel.c[name]).compile(dialect=conn.dialect)
            clauses.append(f"ADD COLUMN {definition} AFTER {after}")
        after = name
    if not conn.scalar(sa.text(
        "SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='channel' AND CONSTRAINT_NAME='ck_channel_unit'"
    )):
        clauses.append(f"ADD CONSTRAINT ck_channel_unit CHECK ({db.UNIT_CHECK})")
    if clauses:
        statement = "ALTER TABLE channel " + ", ".join(clauses)
        print(statement)
        if apply:
            conn.exec_driver_sql(statement)
    return columns | set(FIELDS) if apply else columns


def backfill_openbmi(conn, apply, columns):
    """Upgrade only the original OpenBMI release and the previous loader default."""
    c, r, d, v = db.channel.c, db.recording.c, db.dataset.c, db.release.c
    tasks = [f"sess{session:02}-{task}-{split}" for session in (1, 2)
             for task in ("MI", "ERP", "SSVEP") for split in ("train", "test")]
    rests = [f"{part}-{phase}_rest" for part in tasks for phase in ("pre", "post")]

    def matches(*values):
        # A preview before the schema upgrade cannot query missing fields.
        conditions = []
        for name, value in zip(FIELDS, values, strict=True):
            if name in columns:
                conditions.append(sa.cast(c[name], sa.LargeBinary) ==
                                  (value.encode() if value is not None else None))
        return sa.and_(sa.true(), *conditions)

    eligible = sa.or_(matches("unknown", "unknown", None),
                      matches("loader", "inferred", OPENBMI_DATASET))
    total = 0
    for field, (source, confidence, ref) in OPENBMI_UNITS.items():
        ids = (sa.select(r.recording_id).select_from(db.recording)
               .join(db.release).join(db.dataset)
               .where(d.acronym == "OpenBMI", v.version == RELEASES["OpenBMI"],
                      r.reader_version.in_(("1.0", "1.1")),
                      r.part.in_(rests if field == "rest" else tasks)))
        filters = [c.recording_id.in_(ids), eligible, c.gain == 1, c.offset == 0,
                   sa.cast(c.unit, sa.LargeBinary) == b"uV",
                   c.channel_type == ("EMG" if field == "EMG" else "EEG")]
        count = conn.scalar(sa.select(sa.func.count()).select_from(db.channel).where(*filters))
        if count:
            print("OpenBMI", field, source, confidence, count)
            if apply:
                result = conn.execute(db.channel.update().where(*filters).values(
                    unit_source=source, unit_confidence=confidence, unit_reference=ref))
                if result.rowcount != count:
                    raise RuntimeError("Concurrent change detected, rolling back backfill")
            total += count
    return total


def backfill(conn, apply=False, columns=FIELDS):
    """Classify known imports without reading signal blocks or overwriting reviews."""
    c, r, d, v = db.channel.c, db.recording.c, db.dataset.c, db.release.c
    untouched = [c[name] == (None if name == "unit_reference" else "unknown")
                 for name in FIELDS if name in columns]
    total = backfill_openbmi(conn, apply, columns)
    for dataset, version in RELEASES.items():
        if dataset == "OpenBMI":
            continue
        recordings = (sa.select(r.recording_id).select_from(db.recording)
                      .join(db.release).join(db.dataset)
                      .where(d.acronym == dataset, v.version == version, r.reader_version == "1.0"))
        filters = [c.recording_id.in_(recordings), *untouched]
        if dataset == "BCICIV_1":
            filters.extend([c.gain == 0.1, c.offset == 0])
        gsr = sa.and_(c.channel_type == "GSR", c.ordinal == 36, c.source_label == "GSR",
                      c.fs_hz == 128, c.gain == 1, c.offset == 0)
        # Group by byte-exact units even on case-insensitive MariaDB installations.
        native = sa.cast(c.unit, sa.LargeBinary)
        groups = conn.execute(sa.select(c.channel_type, native, gsr, sa.func.count())
                              .where(*filters).group_by(c.channel_type, native, gsr)).all()
        for kind, raw, is_gsr, count in groups:
            unit = raw.decode() if raw is not None else None
            label, source, confidence, ref = evidence(dataset, kind, unit, gsr=is_gsr)
            if (source, confidence, ref) == ("unknown", "unknown", None):
                continue
            print(dataset, kind, unit, "->", label, source, confidence, count)
            if apply:
                values = dict(unit_source=source, unit_confidence=confidence, unit_reference=ref)
                if label != unit:
                    if unit is not None:
                        raise ValueError("Refusing to overwrite an existing unit")
                    values["unit"] = label
                result = conn.execute(db.channel.update().where(
                    *filters, c.channel_type == kind, native == raw, gsr if is_gsr else ~gsr
                ).values(**values))
                if result.rowcount != count:
                    raise RuntimeError("Concurrent change detected, rolling back backfill")
            total += count
    print("Updated" if apply else "Would update", total, "channel rows")
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="commit changes (default is read-only)")
    args = parser.parse_args()
    engine = sa.create_engine(os.environ["BRAIN_DATABASE_URL"], hide_parameters=True)
    try:
        with engine.begin() as conn:
            if conn.dialect.name not in {"mysql", "mariadb"}:
                parser.error("Use a MariaDB connection")
            print("Database", conn.scalar(sa.text("SELECT DATABASE()")))
            columns = upgrade(conn, args.apply)
        with engine.begin() as conn:
            backfill(conn, args.apply, columns)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
