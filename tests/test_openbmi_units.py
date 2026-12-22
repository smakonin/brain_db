"""OpenBMI x, resting EEG and EMG carry different evidence for the same unit."""

import numpy as np
import pytest
import sqlalchemy as sa
from scipy.io import savemat

import load_openbmi
from brain_db import BrainDB
from brain_import.cli import ingest
from brain_import.schema import channel, recording
from brain_import.units import OPENBMI_DATASET, OPENBMI_UNITS
from migrate_units import backfill


@pytest.mark.parametrize("task", ["MI", "ERP", "SSVEP"])
def test_openbmi_provenance(task, tmp_path):
    path = tmp_path / f"sess01_subj01_EEG_{task}.mat"
    x = np.arange(20).reshape(10, 2) / 10
    data = dict(fs=10, chan=["C3", "C4"], x=x, pre_rest=x, post_rest=x,
                EMG=x, EMG_index=["EMG1", "EMG2"], t=[1, 6], y_dec=[1, 2])
    data["class"] = np.array([["1", "left"], ["2", "right"]], dtype=object)
    savemat(path, {f"EEG_{task}_{split}": data for split in ("train", "test")})

    with BrainDB("sqlite://") as db:
        ingest(db.engine, "OpenBMI", "100542", [path], load_openbmi.read, b"key",
               {"access_tier": "public"})
        before = [db.channels(i) for i in range(1, 7)]
        for group, expected in zip(before, [("x", "EMG"), ("rest",), ("rest",)] * 2, strict=True):
            assert [tuple(ch[k] for k in ("unit_source", "unit_confidence", "unit_reference"))
                    for ch in group] == [OPENBMI_UNITS[key] for key in expected for _ in range(2)]
        assert before[0][0]["unit_confidence"] == "verified"
        assert before[0][2]["unit_confidence"] == before[1][0]["unit_confidence"] == "inferred"
        w = db.window(1, channels=[0, 1], start=0, stop=1, unit="uV")
        np.testing.assert_array_equal(w.data, x.T)
        for rid, ordinal in [(1, 2), (2, 0), (3, 0)]:
            with pytest.raises(ValueError, match="inferred"):
                db.window(rid, channels=[ordinal], start=0, stop=1, unit="V")

        with db.engine.begin() as conn:
            conn.execute(recording.update().where(recording.c.recording_id <= 3)
                         .values(reader_version="1.0"))
            conn.execute(channel.update().values(unit_source="loader", unit_confidence="inferred",
                                                 unit_reference=OPENBMI_DATASET))
            conn.execute(channel.update().where(channel.c.recording_id == 3)
                         .values(unit_source="unknown", unit_confidence="unknown", unit_reference=None))
            assert backfill(conn) == 16
            assert backfill(conn, apply=True) == 16
            assert backfill(conn, apply=True) == 0
        assert before == [db.channels(i) for i in range(1, 7)]
        with db.engine.begin() as conn:
            conn.execute(channel.update().values(unit_source="loader", unit_confidence="inferred",
                                                 unit_reference="manual review"))
            assert backfill(conn, apply=True) == 0
