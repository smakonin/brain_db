"""Privileged half of install.py. Do not invoke directly."""

import datetime as dt
import filecmp
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE))
from install import NGINX, SITE, fetch, run, smoke  # noqa: E402
from site_config import SNIPPET, STAMP, new_site, prepare  # noqa: E402

UNIT = Path("/etc/systemd/system/brainvis.service")
CREDENTIAL = Path("/etc/brainvis/reader.cnf")
BASE = Path("/opt/brainvis")
CURRENT = BASE / "current"


def atomic_write(path, data, mode=0o644):
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".brainvis-")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            os.fchmod(out.fileno(), mode)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def point_to(release):
    candidate = BASE / (".next-" + str(os.getpid()))
    candidate.symlink_to(release, target_is_directory=True)
    os.replace(candidate, CURRENT)


def checked_nginx(host):
    result = subprocess.run([NGINX, "-t"], capture_output=True, text=True)
    if result.returncode or ("conflicting server name" in result.stderr and host in result.stderr):
        raise RuntimeError(
            "Nginx rejected the configuration or found a duplicate hostname. Check sudo nginx -t."
        )


def managed(path):
    if path.is_symlink() or (path.exists() and not path.read_text().startswith(STAMP + "\n")):
        raise ValueError(f"Refusing to overwrite unmanaged file {path}")


def systemctl(*args):
    run("/usr/bin/systemctl", *args)


def status(verb):
    return (
        subprocess.run(["/usr/bin/systemctl", verb, "--quiet", "brainvis.service"]).returncode == 0
    )


def activate(root, site, reader, host):
    if site.resolve() != site or not site.is_relative_to("/etc/nginx") or site == SNIPPET:
        raise ValueError("Invalid Nginx site")
    if reader.is_symlink() or reader.stat().st_mode & 0o077 or not reader.is_file():
        raise ValueError("Expected a private option file")
    if CREDENTIAL.is_symlink() or (
        CREDENTIAL.exists()
        and (
            CREDENTIAL.stat().st_uid
            or CREDENTIAL.stat().st_mode & 0o077
            or not filecmp.cmp(CREDENTIAL, reader, shallow=False)
        )
    ):
        raise ValueError("Existing reader credential differs. Ask the administrator to review it.")
    if any(p.is_symlink() for p in (BASE, BASE / "releases", CREDENTIAL.parent, SNIPPET.parent)):
        raise ValueError("A managed directory is a symlink")
    if CURRENT.exists() and not CURRENT.is_symlink():
        raise ValueError("Expected a release symlink")
    previous = CURRENT.resolve(strict=True) if CURRENT.is_symlink() else None
    if previous and not previous.is_relative_to(BASE / "releases"):
        raise ValueError("Unknown current release")
    before = (root / "original").read_text()
    if before:
        if site.read_text() != before or site.stat().st_uid or site.stat().st_mode & 0o022:
            raise ValueError("The site must be unchanged, owned by root and not group-writable")
    elif site != SITE or site.exists():
        raise ValueError("New site path is occupied")
    expected_host, proposed = prepare(before or new_site(host))
    if host != expected_host or proposed != (root / "proposed").read_text():
        raise ValueError("Proposed change differs from the checked site")
    for path in (UNIT, SNIPPET):
        managed(path)
    was_active, was_enabled = status("is-active"), status("is-enabled")
    if (was_active or was_enabled) and not UNIT.exists():
        raise ValueError("Another brainvis.service exists")
    checked_nginx(host)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    backup = Path("/var/backups/brainvis") / stamp
    backup.mkdir(parents=True, mode=0o700)
    print("Backup directory", backup, flush=True)
    files = {
        site: proposed.encode(),
        SNIPPET: (HERE / "brainvis.conf").read_bytes(),
        UNIT: (HERE / "brainvis.service").read_bytes(),
    }
    snapshots = {}
    for index, path in enumerate(files):
        if path.exists():
            snapshots[path] = (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
            (backup / (str(index) + "-" + path.name)).write_bytes(snapshots[path][0])
    (backup / "paths.txt").write_text(
        "\n".join(map(str, files)) + "\n" + str(previous or "") + "\n"
    )
    if not CREDENTIAL.parent.exists():
        CREDENTIAL.parent.mkdir(mode=0o700)
    if CREDENTIAL.parent.stat().st_uid or CREDENTIAL.parent.stat().st_mode & 0o022:
        raise ValueError("Unsafe credential directory")
    for directory in (BASE, BASE / "releases", SNIPPET.parent):
        if not directory.exists():
            directory.mkdir(mode=0o755)
            directory.chmod(0o755)
        if directory.stat().st_uid or directory.stat().st_mode & 0o022:
            raise ValueError("Unsafe deployment directory")
    staged = root / "release"
    for p in staged.rglob("*"):
        if p.is_symlink() or not (p.is_file() or p.is_dir()):
            raise ValueError("Unexpected file in staged application")
    release = BASE / "releases" / stamp
    shutil.copytree(staged, release, symlinks=True)
    release.chmod(0o755)
    for p in release.rglob("*"):
        if p.is_symlink():
            raise ValueError("Unexpected link in deployed application")
        p.chmod(0o755 if p.is_dir() else 0o644)
    new_credential = not CREDENTIAL.exists()
    changed = []
    try:
        if new_credential:
            atomic_write(CREDENTIAL, reader.read_bytes(), 0o600)
        point_to(release)
        for path in (UNIT, SNIPPET, site):
            if path in snapshots and files[path] == snapshots[path][0]:
                continue
            atomic_write(path, files[path], snapshots.get(path, (None, 0o644))[1])
            changed.append(path)
        checked_nginx(host)
        systemctl("daemon-reload")
        systemctl("restart", "brainvis.service")
        smoke(8975, host, signals=True)
        if not status("is-active"):
            raise RuntimeError("BrainVis failed to start")
        systemctl("reload", "nginx")
        time.sleep(0.4)
        fetch(80, host, "/BrainVis", expected=308)
        smoke(80, host)
        if not was_enabled:
            systemctl("enable", "brainvis.service")
    except (Exception, KeyboardInterrupt):
        print("Restoring the prior Nginx and service configuration.", file=sys.stderr)
        if not was_enabled:
            subprocess.run(["/usr/bin/systemctl", "disable", "brainvis.service"], check=False)
        subprocess.run(["/usr/bin/systemctl", "stop", "brainvis.service"], check=False)
        for path in reversed(changed):
            if path in snapshots:
                atomic_write(path, *snapshots[path])
            else:
                path.unlink(missing_ok=True)
        if previous:
            point_to(previous)
        else:
            CURRENT.unlink(missing_ok=True)
        if new_credential:
            CREDENTIAL.unlink(missing_ok=True)
        systemctl("daemon-reload")
        if was_active:
            systemctl("start", "brainvis.service")
        checked_nginx(host)
        systemctl("reload", "nginx")
        raise
    print(f"BrainVis is running at http://{host}/BrainVis/")


if __name__ == "__main__":
    if os.getuid() != 0 or len(sys.argv) != 5:
        sys.exit("Use install.py as a normal user.")
    os.umask(0o077)
    activate(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
