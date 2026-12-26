"""Test the downloadable script with the actual library and synthetic recordings."""

from contextlib import contextmanager
from pathlib import Path
import subprocess

import numpy as np
import pytest

from brain_db import BrainDB
from brain_import.model import Event, Recording, named
from brain_import.schema import schema
from brain_import.store import write
from examples import remote_brain as example


def test_queries():
    with BrainDB("sqlite://") as db:
        with db.engine.begin() as conn:
            schema.create_all(conn)
            for i, (name, hz, run, partition) in enumerate([
                ("EEGMMI", 160, "03", None),
                ("EEGMMI", 160, "04", None),
                ("BCICIV_1", 1000, None, "eval"),
                ("BCICIV_1", 1000, None, "calib"),
            ]):
                channels = named(["C4", "Cz", "C3"], "EEG", hz, "uV")
                for ch in channels:
                    ch.unit_source, ch.unit_confidence = "synthetic", "verified"
                signal = np.tile([4., 2., 3.], (6 * hz, 1))
                rec = Recording(
                    str(i), str(i), channels, [(0, signal)],
                    [Event(0, "a", "MI:left"), Event(3, "b", "MI:right")],
                    run=run, partition=partition,
                )
                write(conn, name, "1", rec, f"{i:064x}", b"test", {"access_tier": "demo"})
        window = example.first_window(db)
        assert window.recording_id == 2 and window.data.shape == (3, 256)
        np.testing.assert_allclose(window.data[:, 128], [3, 2, 4], rtol=0.002)
        mixed = example.mixed_epochs(db)
        assert mixed.X.shape == (4, 3, 256)
        assert [row.window.recording_id for row in mixed.rows] == [2, 2, 4, 4]
        assert list(mixed.y) == ["MI:left", "MI:right"] * 2


@pytest.mark.parametrize("use_password", [False, True])
def test_connection(monkeypatch, use_password):
    @contextmanager
    def fake_tunnel(user, *, db_password):
        assert db_password == use_password
        assert user == "ssh-user"
        yield "/tmp/test.sock"

    answers = iter(["ssh-user", "db-user"] if use_password else ["ssh-user"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    monkeypatch.setattr(example, "getpass", lambda prompt: "test@/#:%" if use_password else pytest.fail("Unexpected password prompt"))
    monkeypatch.setattr(example, "tunnel", fake_tunnel)
    monkeypatch.setenv("BRAIN_DATABASE_URL", "invalid-old-socket")
    with example.connect(db_password=use_password) as db:
        assert isinstance(db, BrainDB)
        args = db.engine.dialect.create_connect_args(db.engine.url)[1]
        assert args["unix_socket"] == "/tmp/test.sock"
        if use_password:
            assert args["user"] == "db-user" and args["password"] == "test@/#:%"
        else:
            assert args["user"] == "ssh-user" and not args.get("password")
        assert args["database"] == "brain_db" and args["connect_timeout"] == 15


@pytest.mark.parametrize("use_password, target", [
    (False, "/run/mysqld/mysqld.sock"), (True, "127.0.0.1:3306"),
])
def test_failed_ssh_cleans_up(monkeypatch, use_password, target):
    popen = subprocess.Popen
    paths = []

    def fail(command):
        path, destination = command[command.index("-L") + 1].split(":", 1)
        assert destination == target
        paths.append(Path(path))
        return popen(["/usr/bin/false"])

    monkeypatch.setattr(example.subprocess, "Popen", fail)
    with pytest.raises(ConnectionError, match="SSH failed"):
        with example.tunnel("test", db_password=use_password):
            pytest.fail("Failed SSH must not yield a connection")
    assert not paths[0].parent.exists()
