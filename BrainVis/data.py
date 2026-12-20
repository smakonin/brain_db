"""Small, calibrated signal windows from the four public MariaDB views."""

import configparser
import math
import os
import re
import struct
import threading
import time
import zlib
from collections import defaultdict
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

import numpy as np
import pymysql

from .block_cache import BlockCache

CHUNK = 8  # seconds, anchored at zero even when rates differ
MAX_SAMPLES = 600_000
MAX_BLOCK = 32_768  # brain_import.store.write
CATALOG_TTL = 60
_blocks = BlockCache()
_scan_locks = [threading.Lock() for _ in range(37)]
_catalog_lock = threading.Lock()
_catalog = None
_catalog_time = 0
SCAN = """SELECT recording_id AS id, dataset, version, run_no AS run,
                 partition_code AS split, synthetic, ref FROM brainvis_scan"""
# Allow only the controlled vocabulary. Never forward free-text source annotations.
LABELS = frozenset(
    (
        "1 - right",
        "2 - forward",
        "3 - left",
        "4 - backward",
        "artifact",
        "ERP:nontarget",
        "ERP:target",
        "execution:both_hands",
        "execution:feet",
        "execution:left",
        "execution:right",
        "MI:both_hands",
        "MI:feet",
        "MI:foot",
        "MI:left",
        "MI:right",
        "MI:tongue",
        "Movement time",
        "rest",
        "run_start",
        "seizure",
        "SSVEP:down",
        "SSVEP:left",
        "SSVEP:right",
        "SSVEP:up",
        "trial_start",
        *("Sleep stage " + s for s in "1234?RW"),
    )
)


def reader_config():
    # LoadCredential places a private copy in the unit's runtime directory.
    # The ACL for a DynamicUser can set the group-read bit on this copy.
    directory = os.environ.get("CREDENTIALS_DIRECTORY")
    if directory:
        config = Path(directory) / "reader.cnf"
        forbidden = 0o037
    else:
        config = Path(os.environ.get("BRAINVIS_CNF", "~/.config/brainvis/reader.cnf")).expanduser()
        forbidden = 0o077
    if not config.is_file() or not os.access(config, os.R_OK):
        raise FileNotFoundError("Reader option file is unavailable")
    if config.is_symlink() or config.stat().st_mode & forbidden:
        raise PermissionError("Reader option file permissions are too broad")
    options = configparser.ConfigParser(interpolation=None)
    if not options.read(config) or options.get("client", "user", fallback="") != "brainvis_read":
        raise PermissionError("Use the dedicated BrainVis reader account")
    return config


@contextmanager
def reader():
    config = reader_config()
    with (
        pymysql.connect(
            read_default_file=str(config),
            user="brainvis_read",
            database="brain_db",
            connect_timeout=5,
            read_timeout=110,
            write_timeout=8,
            local_infile=False,
            cursorclass=pymysql.cursors.DictCursor,
            charset="utf8mb4",
        ) as conn,
        conn.cursor() as cur,
    ):
        cur.execute("START TRANSACTION READ ONLY")
        yield cur


def first_scan():
    if _catalog and time.monotonic() - _catalog_time < CATALOG_TTL:
        return next(
            (row for row in _catalog if row["dataset"] == "EEGMMI" and row["run"] == "04"),
            _catalog[0],
        )
    with reader() as cur:
        cur.execute("""SELECT recording_id AS id FROM brainvis_scan
                       ORDER BY (dataset='EEGMMI' AND COALESCE(run_no,'')='04') DESC,
                                recording_id LIMIT 1""")
        return cur.fetchone()


def guard(cur, rid):
    cur.execute(SCAN + " WHERE recording_id=%s", (rid,))
    row = cur.fetchone()
    if row is None:
        raise LookupError("Scan unavailable")
    return row


def catalog():
    """Refresh membership and aggregate only previously unseen recordings."""
    global _catalog, _catalog_time
    with _catalog_lock:
        if _catalog is not None and time.monotonic() - _catalog_time < CATALOG_TTL:
            return _catalog
        previous = {s["id"]: s for s in (_catalog or [])}
        with reader() as cur:
            cur.execute(SCAN + " ORDER BY recording_id")
            scans = {s["id"]: s for s in cur.fetchall()}
            missing = []
            for rid, scan in scans.items():
                if (
                    rid in previous
                    and previous[rid]["version"] == scan["version"]
                    and previous[rid]["dataset"] == scan["dataset"]
                ):
                    scans[rid] = previous[rid]
                else:
                    missing.append(rid)
            if missing:
                where = " WHERE recording_id IN %s" if len(missing) < len(scans) else ""
                args = (tuple(missing),) if where else None
                cur.execute(
                    """SELECT recording_id AS id, COUNT(*) AS channels,
                                    MAX(fs_hz) AS hz, MAX(n_samples/fs_hz) AS seconds
                               FROM brainvis_channel"""
                    + where
                    + " GROUP BY recording_id",
                    args,
                )
                for record in cur.fetchall():
                    scans[record["id"]].update(record, events=0, labels=[])
                cur.execute(
                    """SELECT recording_id AS id, COUNT(*) AS events,
                                      GROUP_CONCAT(DISTINCT label ORDER BY label SEPARATOR '|') AS tags
                               FROM brainvis_event"""
                    + where
                    + " GROUP BY recording_id",
                    args,
                )
                for record in cur.fetchall():
                    labels = (record["tags"] or "").split("|")
                    scans[record["id"]].update(
                        events=record["events"], labels=[s for s in labels if s in LABELS]
                    )
        _catalog = [s for s in scans.values() if s.get("seconds", 0) > 0]
        _catalog_time = time.monotonic()
        return _catalog


def _channels(cur, rid):
    cur.execute(
        """SELECT ordinal, mapped_label AS name, channel_type AS kind,
                          fs_hz AS hz, n_samples AS n, unit, gain, `offset`
                   FROM brainvis_channel WHERE recording_id=%s ORDER BY ordinal""",
        (rid,),
    )
    result = cur.fetchall()
    if not result or len(result) > 160:
        raise ValueError("Unsupported channel count")
    for ch in result:
        if not ch["n"] or not 0 < ch["hz"] <= 1000:
            raise ValueError("Invalid channel bounds")
        # Present electric potentials together in microvolts. Do not assign
        # units to recordings where the provider did not specify them.
        factor = {"V": 1e6, "mV": 1e3, "uV": 1, "µV": 1}.get(ch["unit"])
        if factor:
            ch.update(unit="µV", gain=ch["gain"] * factor, offset=ch["offset"] * factor)
        if ch["unit"] == "DegC":
            ch["unit"] = "°C"
        if not re.fullmatch(r"[A-Za-z0-9 +():./_\-]{1,40}", ch["name"]):
            ch["name"] = f"{ch['kind']} {ch['ordinal'] + 1}"
    return result


def detail(rid):
    with reader() as cur:
        scan = guard(cur, rid)
    with _scan_locks[rid % len(_scan_locks)]:
        return {**scan, **_coordinates(rid)}


@lru_cache(maxsize=32)
def _coordinates(rid):
    scan = {}
    with reader() as cur:
        channels = _signal_channels(rid)
        scan["seconds"] = max(ch["n"] / ch["hz"] for ch in channels)
        scan["chunk"] = CHUNK
        scan["channels"] = [
            {k: v for k, v in ch.items() if k not in ("gain", "offset")} for ch in channels
        ]
        cur.execute(
            """SELECT ordinal, onset_s AS t, duration_s AS duration, label, code
                       FROM brainvis_event WHERE recording_id=%s
                       ORDER BY onset_s, ordinal""",
            (rid,),
        )
        events = list(cur.fetchall())
        for event in events:
            if event["label"] not in LABELS:
                event["label"] = None
        scan["events"] = events
        return scan


def decode(row):
    dtype = np.dtype(row["dtype"])
    n = row["n_samples"]
    if dtype.kind not in "iuf" or not 0 < n <= MAX_BLOCK or dtype.itemsize > 8:
        raise ValueError("Invalid signal encoding")
    inflater = zlib.decompressobj()
    expected = n * dtype.itemsize
    raw = inflater.decompress(row["payload"], expected + 1)
    if len(raw) != expected or not inflater.eof or inflater.unused_data:
        raise ValueError("Unexpected signal payload")
    return np.frombuffer(raw, dtype=dtype)


@lru_cache(maxsize=64)
def _signal_channels(rid):
    with reader() as cur:
        return _channels(cur, rid)


def read_chunk(cur, rid, index):
    """Return little-endian float32, channel-major, prefixed by each row length."""
    groups = defaultdict(list)
    output = {}
    total = 0
    channels = _signal_channels(rid)
    for ch in channels:
        first = min(ch["n"], math.ceil(index * CHUNK * ch["hz"]))
        stop = min(ch["n"], math.ceil((index + 1) * CHUNK * ch["hz"]))
        total += stop - first
        if total > MAX_SAMPLES:
            raise ValueError("Window exceeds sample budget")
        if stop > first:
            output[ch["ordinal"]] = np.empty(stop - first, dtype="<f4")
            gap = _blocks.copy(rid, ch["ordinal"], first, output[ch["ordinal"]])
            if gap < stop:
                groups[(first, gap, stop)].append(ch)
        else:
            output[ch["ordinal"]] = np.empty(0, dtype="<f4")
    if not total:
        raise LookupError("Outside this scan")
    for (first, gap, stop), group in groups.items():
        by_id = {ch["ordinal"]: ch for ch in group}
        current = dict.fromkeys(by_id, gap)
        # A source chunk may be shorter than 32,768. Bound the index range
        # while including any block which straddles the left edge.
        cur.execute(
            """SELECT ordinal, first_sample, n_samples, dtype, payload
                 FROM brainvis_block WHERE recording_id=%s AND ordinal IN %s
                   AND first_sample BETWEEN %s AND %s AND first_sample+n_samples > %s
                 ORDER BY ordinal, first_sample""",
            (rid, tuple(by_id), max(0, gap - MAX_BLOCK + 1), stop - 1, gap),
        )
        for row in cur.fetchall():
            i = row["ordinal"]
            ch = by_id[i]
            base = row["first_sample"]
            a, b = max(gap, base), min(stop, base + row["n_samples"])
            if current[i] != a or b <= a:
                raise ValueError("Discontinuous or overlapping blocks")
            samples = (decode(row).astype(float) * ch["gain"] + ch["offset"]).astype("<f4")
            _blocks.put(rid, i, base, samples)
            output[i][a - first : b - first] = samples[a - base : b - base]
            current[i] = b
        if any(t != stop for t in current.values()):
            raise ValueError("Incomplete signal")
    sizes = struct.pack("<" + "I" * len(output), *(len(arr) for arr in output.values()))
    return sizes + b"".join(arr.tobytes() for arr in output.values())


@lru_cache(maxsize=24)
def _cached_chunk(rid, index):
    # This function is called only after checking current access in chunk().
    with reader() as cur:
        return read_chunk(cur, rid, index)


def chunk(rid, index):
    with reader() as cur:
        guard(cur, rid)
    # Serialise cache fills for one scan. Different scans can still load concurrently.
    with _scan_locks[rid % len(_scan_locks)]:
        return _cached_chunk(rid, index)
