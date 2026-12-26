"""Read two seconds of real EEGMMI data through the read-only BrainVis API."""

import json
from urllib.request import urlopen

import numpy as np
from scipy.signal import resample_poly

VIEWER = "http://ensc-mcl-39.engineering.sfu.ca/BrainVis/"
CHANNELS = ("C3", "Cz", "C4")


def fetch(viewer, path):
    with urlopen(f"{viewer.rstrip('/')}/api/{path}", timeout=120) as response:
        return response.read()


def decode_window(channels, chunk):
    """Extract [0, 2) seconds in microvolts, in CHANNELS order, at 128 Hz."""
    # BrainVis sends one uint32 length per channel, then consecutive float32 rows.
    lengths = np.frombuffer(chunk, dtype="<u4", count=len(channels))
    samples = np.frombuffer(chunk, dtype="<f4", offset=lengths.nbytes)
    if lengths.sum() != samples.size:
        raise ValueError("Incomplete BrainVis signal chunk.")

    rows = []
    for name in CHANNELS:
        matches = [i for i, ch in enumerate(channels) if ch["name"] == name]
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one {name} channel.")
        i = matches[0]
        ch = channels[i]
        if ch["unit"] != "µV" or ch["hz"] not in (128, 160):
            raise ValueError(f"Unexpected EEGMMI unit or sample rate for {name}.")
        hz = int(ch["hz"])
        if lengths[i] < 2 * hz:
            raise ValueError(f"Fewer than two seconds of data for {name}.")
        start = int(lengths[:i].sum())
        row = samples[start:start + 2 * hz].astype(float)
        rows.append(resample_poly(row, 128, hz))
    return np.stack(rows)


def read_eeg(viewer=VIEWER):
    """List visible datasets and return the first EEGMMI run 04 window."""
    scans = json.loads(fetch(viewer, "catalog"))
    print("Datasets:", ", ".join(sorted({s["dataset"] for s in scans})))
    ids = [s["id"] for s in scans if s["dataset"] == "EEGMMI" and s["run"] == "04"]
    if not ids:
        raise ValueError("BrainVis has no visible EEGMMI run 04.")
    path = f"scans/{min(ids)}"
    scan = json.loads(fetch(viewer, path))
    chunk = fetch(viewer, f"{path}/chunks/0")
    return decode_window(scan["channels"], chunk)


if __name__ == "__main__":
    try:
        data = read_eeg()
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(
            "Could not read BrainVis. Connect to the SFU network or VPN, "
            f"then check {VIEWER} in your browser. ({exc})"
        ) from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print("EEGMMI run 04 | C3, Cz, C4 | 0–2 s | 128 Hz | µV")
    print(data.shape)
