"""Exercise the workstation example without a server or recordings."""

import json

import numpy as np
import pytest
from scipy.signal import resample_poly

from examples import remote_eeg


@pytest.mark.parametrize("hz", [128, 160])
def test_remote_eeg(monkeypatch, hz):
    scans = [
        {"id": 1, "dataset": "EEGMMI", "run": "03"},
        {"id": 2, "dataset": "Other", "run": "04"},
        {"id": 9, "dataset": "EEGMMI", "run": "04"},
        {"id": 3, "dataset": "EEGMMI", "run": "04"},
    ]
    channels = [{"name": name, "unit": "µV", "hz": hz} for name in ("C4", "X", "C3", "Cz")]
    rows = [np.arange(n, dtype="<f4") + i for i, n in enumerate((400, 17, 360, 500))]
    header = np.array([len(row) for row in rows], dtype="<u4").tobytes()
    responses = {
        "catalog": json.dumps(scans),
        "scans/3": json.dumps({"channels": channels}),
        "scans/3/chunks/0": header + b"".join(row.tobytes() for row in rows),
    }
    monkeypatch.setattr(remote_eeg, "fetch", lambda viewer, path: responses[path])
    data = remote_eeg.read_eeg("http://example.test/BrainVis/")
    assert data.shape == (3, 256)
    for row, index in zip(data, (2, 3, 0)):
        native = rows[index][:2 * hz].astype(float)
        expected = native if hz == 128 else resample_poly(native, 4, 5)
        np.testing.assert_allclose(row, expected)


def test_incomplete_chunk():
    with pytest.raises(ValueError, match="Incomplete"):
        remote_eeg.decode_window([{"name": "C3"}], b"\x01\x00\x00\x00")
