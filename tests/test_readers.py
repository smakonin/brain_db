import zipfile
from pathlib import Path

import numpy as np
import pyedflib
import pytest
import sqlalchemy as sa
from scipy.io import savemat

import load_chbmit
import load_deap
import load_dreamer
import load_seed
import load_tueg
import load_tusz
from brain_import.cli import ingest
from brain_import.download import ACCESS, download, extract
from brain_import.model import Recording, named
from brain_import.schema import action, block
from brain_import.store import channel, event, read_channel, recording


@pytest.fixture
def engine():
    return sa.create_engine("sqlite://")


def run(engine, module, path):
    return ingest(
        engine,
        module.__name__,
        "fixture",
        [path],
        module.read,
        b"k" * 32,
        {"access_tier": "restricted"},
    )


def test_chb17_shared_summary(tmp_path, engine):
    paths = [tmp_path / f"chb17{suffix}_03.edf" for suffix in ("a", "c")]
    for path in paths:
        with pyedflib.EdfWriter(str(path), 1) as writer:
            writer.setLabel(0, "FP1-F7")
            writer.writeSamples([np.ones(256)])
    (tmp_path / "chb17-summary.txt").write_text("".join(
        f"File Name: {path.name}\nNumber of Seizures in File: 0\n" for path in paths
    ))
    for path in paths:
        assert run(engine, load_chbmit, path)["recordings"] == 1
    with engine.connect() as conn:
        rows = conn.execute(sa.select(recording.c.subject_id, recording.c.session_code)).all()
        assert len({r.subject_id for r in rows}) == 1
        assert {r.session_code for r in rows} == {"chb17a", "chb17c"}


def test_chb_separator_keeps_raw_counts(tmp_path, engine):
    path = tmp_path / "chb12_06.edf"
    with pyedflib.EdfWriter(str(path), 2, file_type=pyedflib.FILETYPE_EDF) as writer:
        writer.setLabel(0, "FP1-F7")
        writer.setLabel(1, "-")
        writer.writeSamples([np.ones(256, dtype=np.int32), np.zeros(256, dtype=np.int32)],
                            digital=True)
    with path.open("r+b") as f:
        for field in (120, 128):
            f.seek(256 + field * 2 + 8)
            f.write(b"0       ")
    (tmp_path / "chb12-summary.txt").write_text(
        f"File Name: {path.name}\nNumber of Seizures in File: 0\n"
    )
    stats = run(engine, load_chbmit, path)
    with engine.connect() as conn:
        meta = conn.execute(sa.select(channel).where(channel.c.ordinal == 1)).one()
        assert meta.channel_type == "MISC" and meta.unit is None
        assert (meta.unit_source, meta.unit_confidence) == ("file_header", "unknown")
        assert meta.details["calibration"] == "uncalibrated separator"
        assert sum(len(x) for x in read_channel(conn, 1, 1)) == stats["values"] // 2


def test_seed(tmp_path, engine):
    p = tmp_path / "1_20131027.mat"
    savemat(p, {"aa_eeg1": np.arange(62 * 11).reshape(62, 11)})
    savemat(tmp_path / "label.mat", {"label": [-1]})
    assert run(engine, load_seed, p)["values"] == 682
    with engine.connect() as c:
        assert c.scalar(sa.select(action.c.label)) == "negative"
        assert c.scalar(sa.select(sa.func.count()).select_from(channel)) == 62


def test_deap(tmp_path, engine):
    p = tmp_path / "s01.mat"
    savemat(p, dict(data=np.ones((2, 40, 512)), labels=np.ones((2, 4))))
    assert run(engine, load_deap, p)["values"] == 40960
    with engine.connect() as c:
        channels = c.execute(sa.select(channel).where(channel.c.recording_id == 1)
                             .order_by(channel.c.ordinal)).all()
        assert [i for i, ch in enumerate(channels) if ch.unit] == [36]
        gsr = channels[36]
        assert (gsr.unit, gsr.unit_source, gsr.unit_confidence) == ("Ohm", "documentation", "inferred")
        assert gsr.unit_reference.endswith("#prep")
        assert channels[0].unit_confidence == "unknown"
        assert c.scalar(sa.select(event.c.onset_s)) == 3


def test_dreamer(tmp_path, engine):
    def cells(n):
        a = np.empty(2, object)
        a[0], a[1] = np.ones((n, n)), np.ones((n + 1, n))
        return dict(baseline=a, stimuli=a)

    p = tmp_path / "DREAMER.mat"
    subject = dict(
        EEG=cells(14),
        ECG=cells(2),
        ScoreValence=[3, 4],
        ScoreArousal=[1, 2],
        ScoreDominance=[2, 1],
    )
    savemat(
        p, {"DREAMER": dict(EEG_SamplingRate=128, ECG_SamplingRate=256, Data=subject)}
    )
    assert run(engine, load_dreamer, p)["recordings"] == 4
    with engine.connect() as c:
        assert set(c.scalars(sa.select(channel.c.fs_hz))) == {128, 256}


def test_temple(tmp_path, engine):
    p = tmp_path / "aaaaabcd_s001_t000.edf"
    with pyedflib.EdfWriter(str(p), 2) as f:
        for i in range(2):
            f.setLabel(i, "EEG Fp1-REF")
            f.setSamplefrequency(i, 128)
        f.writeAnnotation(0, 1, "private note")
        f.writeSamples([np.ones(256), np.ones(256)])
    assert run(engine, load_tueg, p)["events"] == 0
    for ext in [".csv", ".csv_bi"]:
        p.with_suffix(ext).write_text(
            "# version = csv_v1.0\nchannel,start_time,stop_time,label,confidence\nFP1-F7,0.5,1.2,seiz,1\n"
        )
    assert run(engine, load_tusz, p)["events"] == 2
    with engine.connect() as c:
        assert set(c.scalars(sa.select(action.c.label))) == {"seiz"}
        assert all("aaaaabcd" not in str(r) for r in c.execute(sa.select(recording)))


def test_atomic_and_repeatable(tmp_path, engine):
    p = tmp_path / "sample"
    p.write_bytes(b"sample")
    x = np.arange(20 * 128, dtype=np.float64).reshape(20, 128)

    def reader(path):
        yield Recording("test", "a", named(map(str, range(128)), "EEG", 250), [(0, x)])

    def attempt():
        return ingest(
            engine, "demo", "1", [p], reader, b"x" * 32, {"access_tier": "restricted"}
        )

    imported = attempt()
    repeated = attempt()
    assert imported["recordings"] == 1
    assert repeated["skipped"] == 1 and repeated["compressed_signal_bytes"] == 0
    assert repeated["uncompressed_signal_bytes"] == 0 and repeated["compression_ratio"] is None
    assert repeated["storage_savings_pct"] is None
    with engine.connect() as c:
        size = c.scalar(sa.select(sa.func.sum(sa.func.length(block.c.payload))))
        assert imported["compressed_signal_bytes"] == size > 0
        assert imported["uncompressed_signal_bytes"] == x.nbytes
        assert imported["compression_ratio"] == pytest.approx(x.nbytes / size)
        assert imported["storage_savings_pct"] == pytest.approx(100 * (1 - size / x.nbytes))
        assert np.array_equal(np.concatenate(list(read_channel(c, 1, 127))), x[:, 127])
    p.write_bytes(b"different")
    with pytest.raises(ValueError, match="changed"):
        attempt()

    def bad(path):
        yield Recording("test", "b", named(["a", "b"], "EEG", 250), [(0, x[:, :1])])

    with pytest.raises(ValueError, match="Empty"):
        ingest(engine, "demo", "1", [p], bad, b"x" * 32, {"access_tier": "restricted"})
    with engine.connect() as c:
        assert c.scalar(sa.select(sa.func.count()).select_from(recording)) == 1


@pytest.mark.parametrize("key", ACCESS)
def test_restricted(key, tmp_path):
    with pytest.raises(SystemExit, match="approval"):
        download(key, tmp_path)


def test_archive_traversal(tmp_path):
    p = tmp_path / "example.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("../escape", "bad")
    with pytest.raises(ValueError, match="Unsafe"):
        extract(p, tmp_path)


def test_download_fixture(tmp_path, monkeypatch):
    source = tmp_path / "data.zip"
    with zipfile.ZipFile(source, "w") as z:
        z.writestr("S1.mat", b"data")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **kw: FakeResponse(source))
    download("BCICIV_3", tmp_path / "output")
    assert (tmp_path / "output/S1.mat").read_bytes() == b"data"


class FakeResponse:
    def __init__(self, path):
        from email.message import Message

        self.headers = Message()
        self.stream = Path(path).open("rb")

    def read(self, n):
        return self.stream.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stream.close()


def test_stats_and_table(tmp_path, engine):
    import json

    from performance import build

    p = tmp_path / "source"
    p.write_bytes(b"data")

    def reader(path):
        yield Recording(
            "anonymous", "a", named(["C3", "Cz"], "EEG", 100), [(0, np.zeros((200, 2)))]
        )

    r = ingest(
        engine, "demo", "one", [p], reader, b"x" * 32, {"access_tier": "restricted"}
    )
    assert (r["duration_s"], r["source_bytes"], r["max_channels"], r["values"]) == (
        2,
        4,
        2,
        400,
    )
    assert r["query_trials_ms"] == [] and r["query_ms"] is None
    r.update(query_ms=1.0)
    r.update(mode="upload", scope="subset", index_bytes=1, analyzed=True)
    for i in [1, 2, 3]:
        (tmp_path / f"{i}.json").write_text(json.dumps(dict(r, seconds=i)))
    build(tmp_path)
    assert "2.000" in (tmp_path / "performance.tex").read_text()
    (tmp_path / "3.json").write_text(json.dumps(dict(r, skipped=1)))
    with pytest.raises(ValueError, match="fresh"):
        build(tmp_path)


def test_tueg_repeated_session_numbers(tmp_path, engine):
    def make(folder, montage, value):
        path = tmp_path / folder / montage / "synthetic_s001_t000.edf"
        path.parent.mkdir(parents=True)
        with pyedflib.EdfWriter(str(path), 1) as f:
            f.setLabel(0, "EEG Fp1-REF")
            f.setSamplefrequency(0, 128)
            f.writeSamples([np.full(128, value, dtype=float)])
        return path

    first = make("s001_20000101", "01_tcp_ar", 1)
    second = make("s001_20000102", "01_tcp_ar", 2)
    other = make("s001_20000102", "02_tcp_le", 3)
    paths = [second, other, first]
    reader = load_tueg.release_reader(paths)

    def upload(files, read):
        return ingest(engine, "TUEG", "fixture", files, read, b"k" * 32,
                      {"access_tier": "restricted"})

    # Simulate a release partially loaded using the original reader.
    assert upload([first], load_tueg.temple)["recordings"] == 1
    result = upload(paths, reader)
    assert (result["recordings"], result["skipped"]) == (2, 1)
    assert upload(paths, load_tueg.read)["skipped"] == 3
    with engine.connect() as c:
        rows = c.execute(sa.select(recording)).all()
        assert len({r.subject_id for r in rows}) == 1
        assert {r.part for r in rows} == {
            "001-000-01_tcp_ar", "001-000-01_tcp_ar-variant2", "001-000-02_tcp_le"
        }
        assert "2000010" not in str(rows)
        variant = next(r for r in rows if r.part.endswith("-variant2"))
        assert variant.details["source_variant"] == 2
