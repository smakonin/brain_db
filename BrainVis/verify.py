"""Compare one public scan per available release with its MariaDB source.

Run on the database host. Network requests stay on loopback. Only aggregate
results are printed. No waveform file is written and no data is modified.
"""

import argparse
import http.client
import json
import math
import zlib

import numpy as np

from .data import reader


def get(port, host, path):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=155)
    try:
        headers = {"Host": host} if host else {}
        connection.request("GET", "/BrainVis/api/" + path, headers=headers)
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Viewer returned {response.status} for {path}")
        return response.read()
    finally:
        connection.close()


def audit(cur, get_bytes, record_id):
    """Check every channel for the first window and all marker times."""
    base = f"scans/{record_id}"
    data = json.loads(get_bytes(base))
    blob = get_bytes(base + "/chunks/0")
    cur.execute(
        """SELECT ordinal, n_samples, fs_hz, gain, `offset`, unit
                   FROM brainvis_channel WHERE recording_id=%s ORDER BY ordinal""",
        (record_id,),
    )
    channels = cur.fetchall()
    if not channels or len(data["channels"]) != len(channels):
        raise ValueError("Channel count mismatch")
    lengths = np.frombuffer(blob, dtype="<u4", count=len(channels))
    seconds = data["chunk"]
    end = math.ceil(max(c["fs_hz"] for c in channels) * seconds)
    cur.execute(
        """SELECT ordinal, n_samples, first_sample, payload, dtype
                   FROM brainvis_block WHERE recording_id=%s AND ordinal IN %s
                   AND first_sample BETWEEN 0 AND %s
                   ORDER BY ordinal, first_sample""",
        (record_id, tuple(c["ordinal"] for c in channels), end - 1),
    )
    blocks = {c["ordinal"]: [] for c in channels}
    for block in cur.fetchall():
        blocks[block["ordinal"]].append(block)
    pos = lengths.nbytes
    for i, c in enumerate(channels):
        published = data["channels"][i]
        size = min(c["n_samples"], math.ceil(c["fs_hz"] * seconds))
        if (
            int(lengths[i]) != size
            or c["fs_hz"] != published["hz"]
            or c["ordinal"] != published["ordinal"]
            or c["n_samples"] != published["n"]
        ):
            raise ValueError("Unexpected sample coordinates or channel order")
        streamed = np.frombuffer(blob, dtype="<f4", offset=pos, count=size)
        pieces = []
        n = 0
        for block in blocks[c["ordinal"]]:
            native = np.frombuffer(zlib.decompress(block["payload"]), dtype=block["dtype"])
            if block["n_samples"] != len(native) or block["first_sample"] != n:
                raise ValueError("Invalid source block sequence")
            pieces.append(native)
            n += len(native)
            if n >= size:
                break
        physical = np.concatenate(pieces)[:size].astype(float) * c["gain"] + c["offset"]
        unit, scale = {"V": ("µV", 1e6), "mV": ("µV", 1e3), "uV": ("µV", 1), "DegC": ("°C", 1)}.get(
            c["unit"], (c["unit"], 1)
        )
        if (
            published["unit"] != unit
            or len(physical) != size
            or not np.allclose(physical * scale, streamed, rtol=1e-6, atol=1e-6, equal_nan=True)
        ):
            raise ValueError("Calibrated sample or unit mismatch")
        pos += size * 4
    if pos != len(blob):
        raise ValueError("Unexpected extra bytes")
    cur.execute(
        """SELECT ordinal,onset_s,duration_s FROM brainvis_event
                   WHERE recording_id=%s ORDER BY onset_s,ordinal""",
        (record_id,),
    )
    markers = [(r["ordinal"], r["onset_s"], r["duration_s"]) for r in cur.fetchall()]
    shown = [(e["ordinal"], e["t"], e["duration"]) for e in data["events"]]
    if markers != shown:
        raise ValueError("Source event time mismatch")
    return len(channels), int(lengths.sum()), len(markers)


def verify(port, host):
    def download(path):
        return get(port, host, path)

    published = json.loads(download("catalog"))
    with reader() as cur:
        cur.execute("SELECT recording_id,dataset,version FROM brainvis_scan")
        live = {(s["recording_id"], s["dataset"], s["version"]) for s in cur.fetchall()}
    catalogue = {(s["id"], s["dataset"], s["version"]) for s in published}
    if not live or catalogue != live or len(catalogue) != len(published):
        raise ValueError(
            "Catalogue does not match the public views. Refresh after imports and retry."
        )
    releases = {}
    for scan in sorted(published, key=lambda s: (s["events"] == 0, s["id"])):
        releases.setdefault((scan["dataset"], scan["version"]), scan["id"])
    print(len(catalogue), "public scans in", len(releases), "releases", flush=True)
    for (dataset, version), rid in sorted(releases.items()):
        with reader() as cur:
            channels, count, events = audit(cur, download, rid)
        print(
            dataset,
            version,
            channels,
            "channels",
            count,
            "samples",
            events,
            "event times verified",
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--port", type=int, default=8975, help="local backend port or local Nginx HTTP port"
    )
    parser.add_argument("--host", help="Host header for a named virtual host")
    args = parser.parse_args()
    verify(args.port, args.host)
