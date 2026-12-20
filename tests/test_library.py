import numpy as np
import pytest
import sqlalchemy as sa
from brain_db import BrainDB
from brain_import.cli import ingest
from brain_import.model import Recording, Channel, Event


@pytest.fixture
def client(tmp_path):
    eng = sa.create_engine("sqlite://")
    for name, fs, scale in [("A", 100, 1), ("B", 200, 1e-6)]:
        path = tmp_path / name
        path.write_bytes(name.encode())

        def read(p):
            for subject in ("a", "b"):
                ch = [
                    Channel("C3", "EEG", fs, "uV" if fs == 100 else "V"),
                    Channel("C4", "EEG", fs, "uV" if fs == 100 else "V"),
                ]
                x = np.array([[2.0, 3.0]] * (3 * fs)) * scale
                if fs == 200:
                    ch = ch[::-1]
                    x = x[:, ::-1]
                yield Recording(
                    subject,
                    "one",
                    ch,
                    [(0, x[:150]), (0, x[150:])],
                    [Event(0, "-"), Event(1, "1", "left"), Event(2, "2", "right")],
                )

        ingest(eng, name, "1", [path], read, b"key", {"access_tier": "restricted"})
    with BrainDB(eng) as db:
        yield db


def test_window(client):
    assert len(client.datasets()) == 2
    assert len(client.recordings(datasets=["A", "B"], subjects=1)) == 1
    w = client.window(1, channels=["C4", "C3"], start=1, stop=2)
    assert w.data.shape == (2, 100)
    np.testing.assert_allclose(w.data[:, 75], [3, 2])
    assert client.events(1)[0]["label"] is None
    with pytest.raises(ValueError, match="missing"):
        client.window(1, channels=["C5"], start=1, stop=2)
    with pytest.raises(IndexError):
        client.window(1, channels=[0], start=-1, stop=0)
    with pytest.raises(ValueError, match="convert"):
        client.window(1, channels=[0], start=0, stop=1, unit="kg")


def test_mashup(client):
    selection = dict(
        datasets=["A", "B"],
        channels=["C3", "C4"],
        labels=["left", "right"],
        tmin=0,
        tmax=1,
        fs=100,
    )
    batch = client.epochs(**selection)
    assert batch.X.shape == (8, 2, 100)
    np.testing.assert_allclose(batch.X[:, :, 50], np.tile([2, 3], (8, 1)), rtol=0.002)
    train, test = batch.split(seed=7, test_size=0.5)
    assert not set(train.groups) & set(test.groups)
    train, test = batch.split(holdout="B")
    assert {e.dataset for e in train.rows} == {"A"}
    assert {e.dataset for e in test.rows} == {"B"}
    labels, classes = train.encode()
    assert test.encode(classes)[0].tolist() == labels.tolist()
    assert [len(b) for b in client.batches(3, **selection)] == [3, 3, 2]
    assert len(client.epochs(**{**selection, "tmax": 1.5}, bounds="skip")) == 4
