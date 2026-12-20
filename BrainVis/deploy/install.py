#!/usr/bin/env python3
"""Stage a reader, exercise a private Nginx copy, then optionally install it."""

import argparse
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from site_config import INCLUDE, SNIPPET, new_site, prepare, test_config

HERE = Path(__file__).resolve().parent
APP = HERE.parent
NGINX = "/usr/sbin/nginx"
PYTHON = "/usr/bin/python3"
DEFAULT_READER = Path("~/.config/brainvis/reader.cnf").expanduser()
SITE = Path("/etc/nginx/conf.d/brainvis.conf")


def run(*args, **opts):
    subprocess.run([str(a) for a in args], check=True, **opts)


def build(root):
    """Build as the invoking user, before requesting any system privileges."""
    release = root / "release"
    web = release / "BrainVis"
    web.mkdir(parents=True)
    for mod in ("__init__.py", "app.py", "data.py", "block_cache.py"):
        shutil.copyfile(APP / mod, web / mod)
    for src in (APP / "static").rglob("*"):
        if src.is_symlink():
            raise ValueError("Static assets must be regular files")
        if src.is_file():
            if src.name.startswith("."):
                continue
            if (
                src.suffix not in (".html", ".js", ".css", ".svg", ".woff2", ".txt")
                and src.name != "sensors.json"
            ):
                raise ValueError("Unexpected asset. Inspect the static directory first.")
            dst = web / src.relative_to(APP)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
    run(PYTHON, "-m", "venv", root / "tools")
    run(
        root / "tools/bin/python",
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--no-compile",
        "--only-binary=:all:",
        "--quiet",
        "--target",
        release / "runtime",
        "-r",
        APP / "requirements.txt",
    )
    return release


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def process(command, **options):
    proc = subprocess.Popen(command, **options)
    try:
        yield proc
    finally:
        proc.terminate()
        try:
            proc.wait(8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def fetch(port, host, path, method="GET", expected=200):
    deadline = time.monotonic() + 12
    while True:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=155)
        try:
            conn.request(method, path, headers={"Host": host})
            response = conn.getresponse()
            body = response.read()
            if response.status != expected:
                raise RuntimeError(f"{path} returned HTTP {response.status}, expected {expected}")
            return body
        except ConnectionRefusedError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.2)
        finally:
            conn.close()


def smoke(port, host, signals=False):
    base = "/BrainVis/"
    if b"<title>BrainVis" not in fetch(port, host, base):
        raise RuntimeError("Unexpected root document")
    if b"setupDialogs" not in fetch(port, host, base + "static/app.js"):
        raise RuntimeError("Unexpected script")
    info = json.loads(fetch(port, host, base + "api/scans/start"))
    if not info["channels"]:
        raise RuntimeError("First scan has no channels")
    if signals:
        data = fetch(port, host, base + f"api/scans/{info['id']}/chunks/0")
        if len(data) <= 4 * len(info["channels"]):
            raise RuntimeError("No signal samples")
    fetch(port, host, base + "api/scans/0", expected=404)
    fetch(port, host, base + "api/catalog", method="POST", expected=405)
    print(f"Checked {info['dataset']} with {len(info['channels'])} channels", flush=True)


def preflight(root, release, reader, host, content):
    server, backend = port(), port()
    while server == backend:
        backend = port()
    conf = root / "nginx.conf"
    conf.write_text(
        test_config(content, (HERE / "brainvis.conf").read_text(), root, server, backend)
    )
    run("systemd-analyze", "verify", HERE / "brainvis.service")
    nginx = [NGINX, "-e", "stderr", "-p", str(root), "-c", str(conf)]
    run(*nginx, "-t")
    # Use the deployed credential lookup path, not the development fallback.
    private = root / "credentials"
    private.mkdir(mode=0o700)
    shutil.copyfile(reader, private / "reader.cnf")
    (private / "reader.cnf").chmod(0o400)
    env = {
        "PATH": "/usr/bin:/bin",
        "PYTHONPATH": str(release / "runtime"),
        "CREDENTIALS_DIRECTORY": str(private),
        "OPENBLAS_NUM_THREADS": "1",
    }
    app = [
        PYTHON,
        "-sB",
        "-m",
        "gunicorn",
        "--bind",
        f"127.0.0.1:{backend}",
        "--timeout",
        "150",
        "--threads",
        "3",
        "--no-control-socket",
        "--log-level",
        "warning",
        "BrainVis.app:app",
    ]
    with process(app, cwd=release, env=env):
        fetch(backend, host, "/BrainVis/")
        with process(nginx):
            fetch(server, host, "/BrainVis", expected=308)
            smoke(server, host, signals=True)
    print("Private Nginx and service checks passed.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--site", type=Path, help="existing single-host HTTP site file in /etc/nginx")
    mode.add_argument(
        "--new-site", metavar="HOST", help="create a new named HTTP site for this unused host"
    )
    parser.add_argument(
        "--reader",
        type=Path,
        default=DEFAULT_READER,
        help="private reader.cnf created by BrainVis.provision",
    )
    parser.add_argument(
        "--check", action="store_true", help="exercise an isolated copy on loopback without sudo"
    )
    args = parser.parse_args()
    if not os.getuid():
        parser.error("Run as an ordinary user. The final installation step will invoke sudo.")
    os.umask(0o077)
    reader = args.reader.expanduser().resolve(strict=True)
    if reader.stat().st_mode & 0o077 or reader.stat().st_uid != os.getuid():
        parser.error("The reader file must belong to you with mode 0600 or 0400")
    site = (args.site or SITE).resolve()
    if not site.is_relative_to("/etc/nginx") or site == SNIPPET:
        parser.error("Expected a site file inside /etc/nginx")
    if args.new_site and site.exists():
        parser.error(f"{site} already exists. Use --site for upgrades.")
    if args.site and not site.is_file():
        parser.error("No existing site at this path")
    original = site.read_text() if args.site else ""
    host, proposed = prepare(original or new_site(args.new_site))
    if not args.check and not sys.stdin.isatty():
        parser.error("An interactive terminal is needed for sudo. For validation only use --check.")
    print(f"Checking {host} on port 80. Will add {INCLUDE} to {site}", flush=True)
    with tempfile.TemporaryDirectory(prefix="brainvis-", dir="/tmp") as temp:
        root = Path(temp)
        release = build(root)
        preflight(root, release, reader, host, proposed)
        if args.check:
            print("No live service, Nginx file or database setting was changed.")
            return
        (root / "original").write_text(original)
        (root / "proposed").write_text(proposed)
        run("sudo", PYTHON, "-I", HERE / "activate.py", root, site, reader, host)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print(f"BrainVis setup stopped. {exc}", file=sys.stderr)
        sys.exit(1)
