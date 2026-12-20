import pytest

from brain_db import BrainDB
from brain_db.__main__ import main


def test_demo_is_offline(monkeypatch, capsys):
    monkeypatch.setenv("BRAIN_DATABASE_URL", "invalid://unreachable")
    main(["demo"])
    assert "(4, 3, 256)" in capsys.readouterr().out
    with BrainDB.demo() as db:
        assert db.datasets()[0]["subjects"] == 2
        assert not db.recordings(origins="human")
        first = db.recordings()[0]["recording_id"]
        w = db.window(first, channels=["C3"], start=0, stop=2)
        assert w.data.shape == (1, 256)


def test_catalogue(monkeypatch, capsys):
    monkeypatch.delenv("BRAIN_DATABASE_URL", raising=False)
    with pytest.raises(SystemExit):
        main(["datasets"])
    assert "BRAIN_DATABASE_URL" in capsys.readouterr().err
    monkeypatch.setenv("BRAIN_DATABASE_URL", "invalid://secret")
    with pytest.raises(SystemExit):
        main(["datasets"])
    assert "secret" not in capsys.readouterr().err
    monkeypatch.setattr("brain_db.__main__.BrainDB", BrainDB.demo)
    main(["datasets"])
    assert "DEMO\t1\t2\t2" in capsys.readouterr().out
