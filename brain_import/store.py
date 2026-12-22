"""Canonical schema with one transaction per recording."""

import hashlib
import hmac
import json
import math
import zlib
from datetime import UTC, datetime

import numpy as np
import sqlalchemy as sa

from . import schema as db
from .access import policy_fingerprint
from .schema import block, channel, event, recording


def fingerprint(paths):
    digest = hashlib.sha256()
    for path in paths:
        with path.open("rb") as f:
            digest.update(hashlib.file_digest(f, "sha256").digest())
    return digest.hexdigest()


def token(key, *parts):
    return hmac.new(key, json.dumps(parts).encode(), "sha256").hexdigest()


def read_channel(conn, rid, ordinal, physical=False):
    """Yield one native channel in sample order. Check bounds and continuity."""
    ch = conn.execute(
        sa.select(channel).where(
            channel.c.recording_id == rid, channel.c.ordinal == ordinal
        )
    ).one()
    pos = 0
    rows = conn.execute(
        sa.select(block)
        .where(block.c.recording_id == rid, block.c.ordinal == ordinal)
        .order_by(block.c.first_sample)
    )
    for row in rows:
        x = np.frombuffer(zlib.decompress(row.payload), dtype=row.dtype)
        if row.first_sample != pos or len(x) != row.n_samples:
            raise ValueError("Invalid signal block")
        pos += len(x)
        yield x.astype(float) * ch.gain + ch.offset if physical else x
    if pos != ch.n_samples:
        raise ValueError("Incomplete channel")


def lookup(conn, table, **keys):
    identity = list(table.primary_key.columns)[0]
    found = conn.scalar(sa.select(identity).filter_by(**keys))
    return (
        found
        if found is not None
        else conn.execute(table.insert().values(**keys)).inserted_primary_key[0]
    )


def electrodes(conn, rid, rec):
    positions = {}
    links = []
    for i, ch in enumerate(rec.channels):
        if ch.kind != "EEG" or ch.name.endswith(("-REF", "-LE", "-AVG")):
            continue
        name = ch.mapped or ch.name.removeprefix("EEG ")
        pairs = [(name, "active")]
        if (
            name.count("-") == 1
            and not name.startswith("EEG-")
            and (rec.reference == "bipolar" or ch.name.startswith("EEG "))
        ):
            a, b = name.split("-")
            pairs = [(a, "active"), (b, "reference")]
        elif rec.reference == "bipolar" or name.startswith("EEG-") or "-" in name:
            continue
        for label, role in pairs:
            if label not in positions:
                x, y = ch.details.get("projection_xy", (None, None))
                positions[label] = dict(
                    recording_id=rid,
                    electrode_no=len(positions),
                    name=label,
                    x=x,
                    y=y,
                    coordinate_frame="source_2d" if x is not None else None,
                    provenance=ch.details.get("position_status", "label_only"),
                )
            links.append(
                dict(
                    recording_id=rid,
                    ordinal=i,
                    electrode_no=positions[label]["electrode_no"],
                    role=role,
                )
            )
    if positions:
        conn.execute(db.electrode.insert(), list(positions.values()))
        conn.execute(db.link.insert(), links)


def write(conn, dataset, release, rec, digest, key, policy):
    if not rec.channels or not rec.subject:
        raise ValueError("Missing subject or channels")
    ident = token(key, dataset, release, rec.subject, rec.part)
    fp = policy_fingerprint(policy)
    row = conn.execute(
        sa.select(recording.c.source_sha256, db.policy.c.fingerprint)
        .join(db.policy)
        .where(recording.c.identity_key == ident)
    ).first()
    if row:
        if row.source_sha256 != digest or row.fingerprint != fp:
            raise ValueError(
                "Source or policy changed. Review and use a new release ID."
            )
        return None
    dataset_id = lookup(conn, db.dataset, acronym=dataset)
    release_id = lookup(conn, db.release, dataset_id=dataset_id, version=release)
    subject_id = lookup(
        conn, db.subject, subject_token=token(key, dataset, rec.subject)
    )
    policy_id = conn.scalar(sa.select(db.policy.c.policy_id).filter_by(fingerprint=fp))
    if policy_id is None:
        policy_id = conn.execute(
            db.policy.insert().values(fingerprint=fp, **policy)
        ).inserted_primary_key[0]
    rid = conn.execute(
        recording.insert().values(
            release_id=release_id,
            subject_id=subject_id,
            policy_id=policy_id,
            identity_key=ident,
            source_sha256=digest,
            origin=rec.origin,
            session_code=rec.session,
            run_code=rec.run,
            part=rec.part,
            partition_code=rec.partition,
            reference=rec.reference,
            filters=rec.filters,
            details=rec.details,
            reader_version="1.1",
        )
    ).inserted_primary_key[0]
    channels = []
    for i, c in enumerate(rec.channels):
        if (
            not c.name
            or c.hz <= 0
            or not all(map(math.isfinite, (c.hz, c.gain, c.offset)))
        ):
            raise ValueError("Invalid channel metadata")
        channels.append(
            dict(
                recording_id=rid,
                ordinal=i,
                source_label=c.name,
                mapped_label=c.mapped or c.name,
                channel_type=c.kind,
                fs_hz=float(c.hz),
                unit=c.unit,
                unit_source=c.unit_source,
                unit_confidence=c.unit_confidence,
                unit_reference=c.unit_reference,
                gain=float(c.gain),
                offset=float(c.offset),
                details=c.details,
            )
        )
    conn.execute(channel.insert(), channels)
    electrodes(conn, rid, rec)
    counts = [0] * len(channels)
    pending = []
    size = 0
    compressed_signal_bytes = 0
    uncompressed_signal_bytes = 0
    for first, values in rec.chunks:
        if (
            values.ndim != 2
            or values.dtype.kind not in "iuf"
            or first < 0
            or first + values.shape[1] > len(channels)
        ):
            raise ValueError("Invalid signal dimensions or dtype")
        for i, col in enumerate(values.T, first):
            for start in range(0, len(col), 32768):
                x = col[start : start + 32768]
                data = zlib.compress(x.tobytes(), 1)
                pending.append(
                    dict(
                        recording_id=rid,
                        ordinal=i,
                        first_sample=counts[i],
                        n_samples=len(x),
                        dtype=x.dtype.str,
                        payload=data,
                    )
                )
                counts[i] += len(x)
                size += len(data)
                compressed_signal_bytes += len(data)
                uncompressed_signal_bytes += x.nbytes
                if size >= 512000 or len(pending) >= 128:
                    conn.execute(block.insert(), pending)
                    size, pending = 0, []
    if pending:
        conn.execute(block.insert(), pending)
    if min(counts) == 0:
        raise ValueError("Empty channel")
    for i, n in enumerate(counts):
        conn.execute(
            channel.update()
            .where(channel.c.recording_id == rid, channel.c.ordinal == i)
            .values(n_samples=n)
        )
    end = max(n / c.hz for n, c in zip(counts, rec.channels))
    events = []
    actions = {}
    for i, e in enumerate(rec.events):
        if not 0 <= e.seconds <= end or (
            e.duration is not None and (not math.isfinite(e.duration) or e.duration < 0)
        ):
            raise ValueError("Invalid event onset or duration")
        if e.label and e.label not in actions:
            actions[e.label] = lookup(conn, db.action, label=e.label)
        events.append(
            dict(
                recording_id=rid,
                ordinal=i,
                onset_s=float(e.seconds),
                duration_s=None if e.duration is None else float(e.duration),
                source_code=str(e.code),
                action_id=actions.get(e.label),
                details=e.details,
            )
        )
    if events:
        conn.execute(event.insert(), events)
    conn.execute(
        db.audit.insert().values(
            recording_id=rid,
            occurred_utc=datetime.now(UTC).replace(tzinfo=None),
            actor=conn.engine.url.username or "local",
            operation="import",
            purpose="ingestion",
            decision="completed",
        )
    )
    return dict(
        duration=end, channels=len(counts), values=sum(counts), events=len(events),
        compressed_signal_bytes=compressed_signal_bytes,
        uncompressed_signal_bytes=uncompressed_signal_bytes,
    )
