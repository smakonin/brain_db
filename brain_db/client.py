"""Read-only data access with explicit channel order, physical units and labels."""

import os
import zlib
from dataclasses import dataclass
from fractions import Fraction
from itertools import islice

import numpy as np
import sqlalchemy as sa
from scipy.signal import resample_poly

from brain_import import schema as db


@dataclass(frozen=True)
class UnitProvenance:
    """Native unit and its evidence before any requested output conversion."""

    unit: str | None
    unit_source: str
    unit_confidence: str
    unit_reference: str | None


@dataclass(frozen=True)
class Window:
    """A channels × samples array and its time and channel coordinates."""

    data: np.ndarray
    channels: tuple
    fs: float
    units: tuple
    recording_id: int
    start: float
    unit_provenance: tuple[UnitProvenance, ...] = ()


@dataclass(frozen=True)
class Epoch:
    """One labelled window with provenance for auditing and grouped splits."""

    window: Window
    label: str
    subject_id: int
    dataset: str
    release: str
    ordinal: int
    onset: float
    partition: str | None
    reference: str | None


class Epochs:
    """Stacked epochs. X has axes (examples, channels, samples), y contains class names."""

    def __init__(self, epochs):
        self.rows = tuple(epochs)
        if not self.rows:
            raise ValueError("No matching labelled epochs")
        first = self.rows[0].window
        self.channels = first.channels
        self.fs = first.fs
        self.units = first.units
        self.unit_provenance = tuple(e.window.unit_provenance for e in self.rows)
        for e in self.rows:
            w = e.window
            if (w.channels, w.fs, w.units, w.data.shape) != (
                self.channels,
                self.fs,
                self.units,
                first.data.shape,
            ):
                raise ValueError("Inconsistent channels, units, rate or window length")
        self.X = np.stack([e.window.data for e in self.rows])
        self.y = np.array([e.label for e in self.rows])
        self.groups = np.array([e.subject_id for e in self.rows])

    def __len__(self):
        return len(self.rows)

    def encode(self, classes=None):
        """Return zero-based class IDs and their ordered names. Reuse training names on test."""
        names = tuple(sorted(set(self.y))) if classes is None else tuple(classes)
        if len(set(names)) != len(names) or set(self.y) - set(names):
            raise ValueError("Duplicate class name or label absent from class list")
        return np.array([names.index(y) for y in self.y], dtype=np.int64), names

    def split(self, *, test_size=0.2, seed=0, holdout=None):
        """Return train and test Epochs with disjoint subject IDs.

        Set holdout to a dataset acronym to test on that corpus. Otherwise
        test_size is the approximate fraction of participants held out.
        Splits are reproducible but not stratified. Check class counts before fitting.
        """
        datasets = {r.dataset for r in self.rows}
        if {"TUEG", "TUSZ"} <= datasets:
            raise ValueError(
                "TUEG and TUSZ may overlap. Resolve participant linkage before splitting."
            )
        if holdout is not None:
            mask = np.array([r.dataset == holdout for r in self.rows])
        else:
            ids = np.unique(self.groups)
            if not 0 < test_size < 1 or len(ids) < 2:
                raise ValueError("Need at least two subjects and 0 < test_size < 1")
            n = max(1, min(len(ids) - 1, round(len(ids) * test_size)))
            mask = np.isin(
                self.groups, np.random.default_rng(seed).permutation(ids)[:n]
            )
        if (
            not mask.any()
            or mask.all()
            or set(self.groups[mask]) & set(self.groups[~mask])
        ):
            raise ValueError("Holdout must create nonempty subject-disjoint sets")
        return tuple(
            Epochs(e for e, m in zip(self.rows, mask) if m == part)
            for part in (False, True)
        )


def _items(values):
    return (values,) if isinstance(values, (str, int)) else tuple(values)


def _factor(source, unit):
    if unit is None or source == unit:
        return 1.0
    volts = {"V": 1.0, "mV": 1e-3, "uV": 1e-6, "µV": 1e-6, "μV": 1e-6, "nV": 1e-9}
    if source not in volts or unit not in volts:
        raise ValueError(f"Cannot convert {source!r} to {unit!r}")
    return volts[source] / volts[unit]


def _slice(conn, rid, c, start, stop, rate, unit):
    hz = c["fs_hz"]
    lo, hi = round(start * hz), round(stop * hz)
    if start < 0 or stop > c["n_samples"] / hz + 1e-9 or hi <= lo:
        raise IndexError(f"Window outside recording {rid} or shorter than one sample")
    b = db.block.c
    q = (
        sa.select(db.block)
        .where(
            b.recording_id == rid,
            b.ordinal == c["ordinal"],
            b.first_sample < hi,
            b.first_sample + b.n_samples > lo,
        )
        .order_by(b.first_sample)
    )
    pieces = []
    pos = lo
    for row in conn.execute(q):
        x = np.frombuffer(zlib.decompress(row.payload), dtype=row.dtype)
        a = max(lo, row.first_sample)
        end = min(hi, row.first_sample + len(x))
        if len(x) != row.n_samples or a != pos:
            raise ValueError("Corrupt block, gap or overlap")
        pieces.append(x[a - row.first_sample : end - row.first_sample])
        pos = end
    if pos != hi:
        raise ValueError("Missing signal samples")
    signal = np.concatenate(pieces).astype(float) * c["gain"] + c["offset"]
    signal *= _factor(c["unit"], unit)
    if rate != hz:
        ratio = Fraction(rate / hz).limit_denominator(10000)
        if not np.isclose(float(ratio), rate / hz, rtol=1e-9, atol=0):
            raise ValueError("Rate ratio too imprecise")
        signal = resample_poly(signal, ratio.numerator, ratio.denominator)
    n = round((stop - start) * rate)
    if n < 1 or len(signal) < n:
        raise ValueError("Use a duration aligned to the source and target sample grids")
    return signal[:n]


class BrainDB:
    """Read recordings through a SQLAlchemy URL or Engine.

    With no URL the client reads BRAIN_DATABASE_URL. Use a read-only account.
    A caller-provided Engine remains owned by the caller.
    """

    def __init__(self, url=None):
        self.owns_engine = not isinstance(url, sa.engine.Engine)
        self._channel_columns = None
        self.engine = (
            sa.create_engine(
                url or os.environ["BRAIN_DATABASE_URL"], hide_parameters=True
            )
            if self.owns_engine
            else url
        )

    @classmethod
    def demo(cls):
        """Open synthetic EEG in a private in-memory database, ignoring BRAIN_DATABASE_URL.

        Use as a context manager. Two synthetic participants each have a left and
        a right cue. This example checks data handling and has no physiological meaning.
        """
        import hashlib
        from brain_import.model import Event, Recording, named
        from brain_import.store import write

        client = cls("sqlite://")
        hz = 128
        t = np.arange(6 * hz) / hz
        key = os.urandom(32)
        try:
            with client.engine.begin() as conn:
                db.schema.create_all(conn)
                for i in range(2):
                    x = np.column_stack([
                        np.sin(2 * np.pi * freq * t + i) for freq in (8, 10, 12)
                    ])
                    rec = Recording(
                        str(i), "example", named(["C3", "Cz", "C4"], "EEG", hz, "uV"),
                        [(0, x)], [Event(1, "L", "left"), Event(4, "R", "right")],
                        origin="synthetic",
                    )
                    for ch in rec.channels:
                        ch.unit_source, ch.unit_confidence = "synthetic", "verified"
                        ch.unit_reference = "BrainDB.demo"
                    write(conn, "DEMO", "1", rec, hashlib.sha256(x.tobytes()).hexdigest(),
                          key, {"access_tier": "demo"})
        except Exception:
            client.close()
            raise
        return client

    def __enter__(self):
        return self

    def close(self):
        """Release this client's connection pool."""
        if self.owns_engine:
            self.engine.dispose()

    def __exit__(self, *exc):
        self.close()

    def _rows(self, statement):
        with self.engine.connect() as conn:
            return [dict(r) for r in conn.execute(statement).mappings()]

    def datasets(self):
        """Return dataset acronyms, versions, subject counts and recording counts."""
        d, r, s = db.dataset.c, db.release.c, db.recording.c
        return self._rows(
            sa.select(
                d.acronym,
                r.version,
                sa.func.count().label("recordings"),
                sa.func.count(sa.distinct(s.subject_id)).label("subjects"),
            )
            .select_from(db.recording)
            .join(db.release)
            .join(db.dataset)
            .group_by(d.acronym, r.version)
            .order_by(d.acronym, r.version)
        )

    def recordings(
        self,
        *,
        datasets=None,
        releases=None,
        subjects=None,
        sessions=None,
        runs=None,
        partitions=None,
        origins=None,
        ids=None,
    ):
        """Filter metadata by one value or a list per field. Filters are combined with AND.

        Values match stored codes. For example, EEGMMI run codes are two digits.
        Results include acquisition metadata, access tier and source partition.
        """
        r = db.recording.c
        q = (
            sa.select(
                r.recording_id,
                r.subject_id,
                r.session_code,
                r.run_code,
                r.part,
                r.origin,
                r.partition_code,
                r.reference,
                r.filters,
                r.line_hz,
                r.policy_id,
                db.policy.c.access_tier,
                db.dataset.c.acronym.label("dataset"),
                db.release.c.version.label("release"),
            )
            .select_from(db.recording)
            .join(db.release)
            .join(db.dataset)
            .join(db.policy, db.policy.c.policy_id == r.policy_id)
        )
        for column, values in [
            (db.dataset.c.acronym, datasets),
            (db.release.c.version, releases),
            (r.subject_id, subjects),
            (r.session_code, sessions),
            (r.run_code, runs),
            (r.partition_code, partitions),
            (r.origin, origins),
            (r.recording_id, ids),
        ]:
            if values is not None:
                q = q.where(column.in_(_items(values)))
        return self._rows(q.order_by(r.recording_id))

    def channels(self, rid):
        """Return ordered channel dictionaries with native unit, evidence and calibration.

        unit_source identifies the evidence, unit_confidence is verified, inferred
        or unknown, and unit_reference contains a citation or file field when available.
        Reopen the client after migrating an older database.
        """
        c = db.channel.c
        if self._channel_columns is None:
            names = {col["name"] for col in sa.inspect(self.engine).get_columns("channel")}
            defaults = {"unit_source": "unknown", "unit_confidence": "unknown", "unit_reference": None}
            self._channel_columns = [
                col if col.name in names else sa.literal(defaults[col.name]).label(col.name)
                for col in c
            ]
        return self._rows(
            sa.select(*self._channel_columns).where(c.recording_id == rid).order_by(c.ordinal)
        )

    def events(self, rid, labels=None):
        """Return relative onsets, durations, source codes and optional action labels."""
        e = db.event.c
        q = (
            sa.select(db.event, db.action.c.label)
            .outerjoin(db.action)
            .where(e.recording_id == rid)
        )
        if labels is not None:
            q = q.where(db.action.c.label.in_(_items(labels)))
        return self._rows(q.order_by(e.onset_s, e.ordinal))

    def window(self, rid, *, channels, start, stop, fs=None, unit=None):
        """Read [start, stop) in seconds at native or specified Hz.

        Channels are ordered mapped names or zero-based integers. Request fs
        when mixing rates. Without unit, calibrated native units are returned.
        An explicit unit requires verified native units. Window.unit_provenance
        retains the original evidence in the requested channel order.
        """
        return self._window(rid, self.channels(rid), channels, start, stop, fs, unit)

    def _window(self, rid, info, channels, start, stop, fs, unit):
        wanted = _items(channels)
        if not wanted or not np.isfinite([start, stop]).all() or stop <= start:
            raise ValueError("Provide channels and an increasing finite time range")
        selected = []
        for name in wanted:
            field = "mapped_label" if isinstance(name, str) else "ordinal"
            matches = [c for c in info if c[field] == name]
            if len(matches) != 1:
                raise ValueError(
                    f"Recording {rid}: missing or ambiguous channel {name!r}. Check channels()."
                )
            selected.append(matches[0])
        if len({c["ordinal"] for c in selected}) != len(selected):
            raise ValueError("Repeated channel")
        if unit is not None:
            for c in selected:
                if c["unit_confidence"] != "verified":
                    raise ValueError(
                        f"Cannot convert {c['mapped_label']}: {c['unit_confidence']} native unit. "
                        "Use unit=None to inspect native values."
                    )
        rates = {c["fs_hz"] for c in selected}
        if fs is None and len(rates) > 1:
            raise ValueError("Mixed sample rates require fs")
        rate = float(fs if fs is not None else rates.pop())
        if rate <= 0 or not np.isfinite(rate):
            raise ValueError("Invalid sampling rate")
        with self.engine.connect() as conn:
            data = np.stack(
                [_slice(conn, rid, c, start, stop, rate, unit) for c in selected]
            )
        return Window(
            data,
            tuple(c["mapped_label"] for c in selected),
            rate,
            tuple(unit or c["unit"] for c in selected),
            rid,
            start,
            tuple(UnitProvenance(c["unit"], c["unit_source"], c["unit_confidence"],
                                 c["unit_reference"]) for c in selected),
        )

    def iter_epochs(
        self,
        *,
        channels,
        labels,
        tmin,
        tmax,
        fs,
        unit="uV",
        origins="human",
        bounds="raise",
        label_map=None,
        **filters,
    ):
        """Yield labelled epochs from one or more datasets without stacking the corpus.

        tmin and tmax are seconds relative to the event. labels selects stored
        actions before label_map is applied. Use bounds='skip' to omit windows
        that extend beyond a recording. Other filters pass to recordings().
        """
        if bounds not in ("raise", "skip") or not labels:
            raise ValueError("Specify action labels and bounds='raise' or 'skip'")
        for row in self.recordings(origins=origins, **filters):
            rid = row["recording_id"]
            events = self.events(rid, labels)
            if not events:
                continue
            info = self.channels(rid)
            for e in events:
                t = e["onset_s"]
                try:
                    w = self._window(rid, info, channels, t + tmin, t + tmax, fs, unit)
                except IndexError:
                    if bounds == "skip":
                        continue
                    raise
                label = (label_map or {}).get(e["label"], e["label"])
                yield Epoch(
                    w,
                    label,
                    row["subject_id"],
                    row["dataset"],
                    row["release"],
                    e["ordinal"],
                    t,
                    row["partition_code"],
                    row["reference"],
                )

    def epochs(self, **selection):
        """Stack iter_epochs into memory. Use batches for larger selections."""
        return Epochs(self.iter_epochs(**selection))

    def batches(self, batch_size, **selection):
        """Yield bounded Epochs batches in recording and event order, including the last partial batch."""
        if not isinstance(batch_size, int) or batch_size < 1:
            raise ValueError("Use a positive batch size")
        it = self.iter_epochs(**selection)
        while batch := list(islice(it, batch_size)):
            yield Epochs(batch)
