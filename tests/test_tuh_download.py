"""End-to-end rsync checks over a local stand-in for the remote shell."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from brain_import.tuh_download import SERVER

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def local(tmp_path, monkeypatch):
    rsync = shutil.which("rsync")
    if not rsync:
        pytest.skip("rsync required for Temple transfer tests")
    # PATH contains no real ssh executable, so this cannot reach an external host.
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "rsync").symlink_to(rsync)
    ssh = tools / "ssh"
    ssh.write_text("""#!/bin/sh
printf '%s\\n' "$@" >> "$HOME/invocations"
while [ "$#" -gt 0 ] && [ "$1" != rsync ]; do shift; done
[ "$1" = rsync ] && [ "$2" = --server ] && [ "$3" = --sender ] || exit 40
cd "$HOME/provider" || exit 41
exec "$@"
""")
    ssh.chmod(0o700)
    monkeypatch.setenv("PATH", str(tools))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("BRAIN_DATABASE_URL", raising=False)
    key = tmp_path / ".ssh/tuh_eeg_ed25519"
    key.parent.mkdir()
    key.touch(mode=0o600)
    remote = tmp_path / "provider/data/tuh_eeg"
    remote.mkdir(parents=True)
    (remote / "TEST").write_text("fixture")
    return remote


def run(tmp_path, script, *args, ok=True):
    proc = subprocess.run(
        [sys.executable, str(ROOT / script), "--data-dir", str(tmp_path / "local"), *args],
        check=False, capture_output=True, text=True, timeout=60,
    )
    assert (proc.returncode == 0) == ok, proc.stderr
    return proc


@pytest.mark.parametrize("script,corpus,release", [
    ("load_tueg.py", "tuh_eeg", "v2.0.2"),
    ("load_tusz.py", "tuh_eeg_seizure", "v2.0.6"),
])
def test_transfer(tmp_path, local, script, corpus, release):
    src = local / corpus / release / "edf/train/01_tcp_ar"
    src.mkdir(parents=True)
    signal = "abcdefgh_s001_t001.edf"
    (src / "notes.txt").write_text("excluded")
    (local / "source").write_text("fixture")
    (src / signal).symlink_to(local / "source")
    for suffix in (".csv", ".csv_bi"):
        (src / signal).with_suffix(suffix).write_text("events")
    run(tmp_path, script, "--check-access")
    assert not (tmp_path / "local").exists()
    log = tmp_path / "invocations"
    args = log.read_text()
    assert "data/tuh_eeg/TEST" in args and "StrictHostKeyChecking=ask" in args
    assert str(tmp_path / ".ssh/tuh_eeg_ed25519") in args
    assert "IdentitiesOnly=yes" in args and "IdentityAgent=none" in args
    assert all(part in args for part in SERVER.split("@"))
    target = tmp_path / "local" / release / "edf/train/01_tcp_ar" / signal
    run(tmp_path, script, "--estimate")
    assert not target.exists()
    run(tmp_path, script, "--download-only")
    assert "StrictHostKeyChecking=yes" in log.read_text()
    assert "BatchMode=yes" in log.read_text()
    assert target.read_text() == "fixture" and not target.is_symlink()
    assert not (target.parent / "notes.txt").exists()
    for suffix in (".csv", ".csv_bi"):
        assert target.with_suffix(suffix).exists() == (script == "load_tusz.py")
    stamp = target.stat().st_mtime_ns
    run(tmp_path, script, "--download-only")
    assert target.stat().st_mtime_ns == stamp


def test_fail_closed(tmp_path, local):
    key = tmp_path / "alternate key"
    for args in (["--ssh-key", str(key)], ["--sample"], ["--release", "../escape"],
                 ["--limit-files", "1"], ["--check-access"]):
        run(tmp_path, "load_tueg.py", "--download-only", *args, ok=False)
    key.touch()
    key.chmod(0o644)
    run(tmp_path, "load_tusz.py", "--check-access", "--ssh-key", str(key), ok=False)
    assert not (tmp_path / "invocations").exists()
    key.chmod(0o600)
    run(tmp_path, "load_tusz.py", "--check-access", "--ssh-key", str(key))
    assert str(key) in (tmp_path / "invocations").read_text()
    proc = run(tmp_path, "load_tusz.py", "--download", ok=False)
    assert "No import was started" in proc.stderr
