"""Non-destructive checks for the public viewer. No fixture database required."""

import os
import struct
import zlib

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("flask")
pytest.importorskip("pymysql")

from brain_import.access import PUBLIC_RELEASES, default_policy
from brain_import.download import ACCESS
from BrainVis import data
from BrainVis.app import app
from BrainVis.block_cache import BlockCache
from BrainVis.deploy.site_config import INCLUDE, new_site, prepare
from BrainVis.deploy.site_config import test_config as sandbox_config


def test_collection_boundary():
    assert len(PUBLIC_RELEASES) == 10
    assert set(PUBLIC_RELEASES).isdisjoint(ACCESS)
    assert all(default_policy(d)["access_tier"] == "public" for d in PUBLIC_RELEASES)
    assert all(default_policy(d)["access_tier"] == "restricted" for d in [*ACCESS, "New"])


def test_credentials(monkeypatch, tmp_path):
    """A transient unit may receive access through a service-user ACL."""
    path = tmp_path / "reader.cnf"
    path.write_text("[client]\nuser=brainvis_read\n")
    path.chmod(0o600)
    monkeypatch.delenv("CREDENTIALS_DIRECTORY", raising=False)
    monkeypatch.setenv("BRAINVIS_CNF", os.fspath(path))
    assert data.reader_config() == path
    path.chmod(0o440)
    with pytest.raises(PermissionError):
        data.reader_config()
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", os.fspath(tmp_path))
    monkeypatch.setenv("BRAINVIS_CNF", "%d/reader.cnf")
    assert data.reader_config() == path
    path.chmod(0o444)
    with pytest.raises(PermissionError):
        data.reader_config()
    path.chmod(0o600)
    path.write_text("[client]\nuser=loader\n")
    with pytest.raises(PermissionError):
        data.reader_config()


def test_adjacent_cache_blocks():
    blocks = BlockCache(limit=48)
    for n in (0, 4, 8):
        blocks.put(1, 2, n, np.arange(n, n + 4, dtype="<f4"))
    a = np.empty(7, dtype="<f4")
    assert blocks.copy(1, 2, 3, a) == 10
    np.testing.assert_array_equal(a, np.arange(3, 10))
    assert blocks.copy(1, 3, 3, a) == 3
    blocks.put(1, 2, 12, np.arange(12, 16, dtype="<f4"))
    assert blocks.used <= 48 and blocks.copy(1, 2, 0, a) == 0
    assert blocks.copy(2, 2, 3, a) == 3


class Source:
    """Stand-in for a read cursor with two adjacent zlib payloads."""

    def __init__(self, bad=0):
        self.calls = 0
        self.bad = bad

    def execute(self, sql, params):
        self.calls += 1
        self.start = params[-1]
        self.stop = params[-2] + 1

    def fetchall(self):
        for first, stop in ((0, 12), (12 + self.bad, 24)):
            if stop > self.start and first < self.stop:
                yield dict(
                    ordinal=0,
                    first_sample=first,
                    n_samples=stop - first,
                    dtype="<i2",
                    payload=zlib.compress(np.arange(first, stop, dtype="<i2").tobytes()),
                )


def prepare_blocks(monkeypatch):
    monkeypatch.setattr(data, "_blocks", BlockCache())
    monkeypatch.setattr(
        data,
        "_signal_channels",
        lambda rid: [dict(ordinal=0, n=24, hz=1.0, gain=0.25, offset=-1.5)],
    )


def test_calibration_boundaries_and_reuse(monkeypatch):
    prepare_blocks(monkeypatch)
    cursor = Source()
    for index in (0, 1, 2):
        body = data.read_chunk(cursor, 1, index)
        assert struct.unpack_from("<I", body)[0] == 8
        samples = np.frombuffer(body, dtype="<f4", offset=4)
        np.testing.assert_array_equal(samples, np.arange(index * 8, index * 8 + 8) * 0.25 - 1.5)
    assert cursor.calls == 2
    with pytest.raises(LookupError):
        data.read_chunk(cursor, 1, 3)


@pytest.mark.parametrize("bad", [-1, 1])
def test_missing_or_overlapping_source_data(monkeypatch, bad):
    prepare_blocks(monkeypatch)
    with pytest.raises(ValueError):
        data.read_chunk(Source(bad), 1, 1)


def test_payload_bounds():
    row = dict(dtype="<f4", n_samples=2, payload=zlib.compress(b"x" * 20))
    with pytest.raises(ValueError):
        data.decode(row)
    with pytest.raises(ValueError):
        data.decode(dict(row, dtype="O"))


def test_http_restrictions(monkeypatch):
    def missing(*args):
        raise LookupError("Private error that must stay hidden")

    monkeypatch.setattr(data, "detail", missing)
    monkeypatch.setattr(data, "chunk", missing)
    with app.test_client() as client:
        root = client.get("/BrainVis/")
        assert root.status_code == 200
        assert "frame-ancestors 'none'" in root.headers["Content-Security-Policy"]
        for path in (
            "api/scans/12",
            "api/scans/12/chunks/0",
            "api/scans/0",
            "api/scans/-1",
            "static/../data.py",
            "../datasets/",
            "deploy/brainvis.service",
        ):
            response = client.get("/BrainVis/" + path)
            assert response.status_code == 404
            assert b"Private error" not in response.data
        assert client.post("/BrainVis/api/catalog").status_code == 405
        assert client.get("/BrainVis/api/scans/2").headers["Cache-Control"] == "no-store"


def test_site_patch_preserves_existing_routes(tmp_path):
    before = "server {\n    listen 80;\n    server_name lab.example.edu;\n    location /other { return 404; }\n}\n"
    host, updated = prepare(before)
    assert host == "lab.example.edu"
    assert updated.replace("    " + INCLUDE + "\n", "") == before
    assert prepare(updated)[1] == updated
    assert prepare(new_site(host))[0] == host
    isolated = sandbox_config(updated, "proxy_pass http://127.0.0.1:8975;", tmp_path, 17111, 17112)
    assert "listen 127.0.0.1:17111;" in isolated and "listen 80;" not in isolated
    assert "127.0.0.1:17112;" in isolated
    for invalid in (
        before + before,
        before.replace("80;", "443 ssl;"),
        before.replace("/other", "/BrainVis/"),
        before.replace("lab.example.edu", "_"),
    ):
        with pytest.raises(ValueError):
            prepare(invalid)


def test_unexpected_host():
    with pytest.raises(ValueError):
        new_site("lab.example.edu;\ninclude /different.conf")
