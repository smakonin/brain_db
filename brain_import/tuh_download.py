"""Temple's restricted rsync service. No network access on import or local reads."""

import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

# https://isip.piconepress.com/projects/nedc/html/tuh_eeg/index.shtml
SERVER = "nedc-tuh-eeg@www.isip.piconepress.com"
CORPORA = {
    "TUEG": ("tuh_eeg", "v2.0.2"),
    "TUSZ": ("tuh_eeg_seizure", "v2.0.6"),
}
DEFAULT_KEY = "~/.ssh/tuh_eeg_ed25519"
PARTIAL = ".rsync-partial"


def options(parser, dataset):
    group = parser.add_argument_group("Temple rsync (after access confirmation)")
    group.add_argument("--ssh-key", type=Path, default=Path(DEFAULT_KEY),
                       help=f"private key path (default: {DEFAULT_KEY})")
    group.add_argument("--check-access", action="store_true",
                       help="fetch only Temple's TEST entry and exit without database access")
    group.add_argument("--estimate", action="store_true",
                       help="contact Temple for rsync dry-run statistics without downloading signals")
    group.description = (
        f"Use --check-access first, then --estimate or --download-only. "
        f"The default release is {CORPORA[dataset][1]}. "
        "Use --release vX.Y.Z for a different approved release."
    )


def configure(parser, args, dataset):
    transfer = args.download or args.download_only or args.estimate or args.check_access
    if (args.check_access or args.estimate) and (
        args.upload or args.download or args.download_only or args.input_file
        or args.check_access and args.estimate
    ):
        parser.error("--check-access and --estimate are standalone commands")
    if transfer and (args.sample or args.limit_files is not None or args.input_file):
        parser.error("File limits do not limit a Temple transfer. Use --check-access for TEST.")
    if args.check_access:
        return
    if transfer:
        args.release = args.release or CORPORA[dataset][1]
        if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", args.release):
            parser.error("Temple downloads require --release vX.Y.Z")
        args.data_dir /= args.release
    elif args.data_dir.is_dir() and not args.input_file:
        versions = [d for d in args.data_dir.iterdir()
                    if d.is_dir() and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", d.name)]
        if versions:
            if args.release is None and not args.upload and len(versions) == 1:
                args.data_dir = versions[0]
            elif args.release in {d.name for d in versions}:
                args.data_dir /= args.release
            else:
                parser.error("Choose an existing Temple version with --release vX.Y.Z")


def ssh_command(key, interactive):
    key = key.expanduser().absolute()
    if not key.is_file() or key.name.endswith(".pub"):
        raise SystemExit(f"Missing Temple private key at {key}. Specify --ssh-key PATH.")
    if key.stat().st_mode & 0o077:
        raise SystemExit(f"Restrict key permissions first: chmod 600 {shlex.quote(str(key))}")
    return shlex.join([
        "ssh", "-F", "/dev/null", "-i", str(key),
        "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none",
        "-o", "PreferredAuthentications=publickey", "-o", "ConnectTimeout=30",
        "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=4",
        "-o", "BatchMode=no" if interactive else "BatchMode=yes",
        "-o", "StrictHostKeyChecking=ask" if interactive else "StrictHostKeyChecking=yes",
    ])


def transfer(dataset, args):
    """Transfer a versioned release, or test the key independently of the database."""
    for executable in ("ssh", "rsync"):
        if not shutil.which(executable):
            raise SystemExit(f"Install {executable} to download Temple data.")
    # Temple uses symlinks from derived corpora into TUEG. Follow those on the sender.
    cmd = ["rsync", "-rLt", "--stats", "-e", ssh_command(args.ssh_key, args.check_access)]
    base = f"{SERVER}:data/tuh_eeg/"
    if args.check_access:
        print("Verify any new SSH host fingerprint with Temple before accepting.", flush=True)
        with tempfile.TemporaryDirectory(prefix="tuh-test-") as tmp:
            _run([*cmd, base + "TEST", tmp + "/"])
            if not any(Path(tmp).iterdir()):
                raise SystemExit("Temple returned an empty TEST result. Check access.")
        print("Temple TEST transfer succeeded. No corpus was downloaded.")
        return
    directory, _ = CORPORA[dataset]
    cmd.extend([f"--partial-dir={PARTIAL}", "--include=*/", "--include=*.[eE][dD][fF]"])
    if dataset == "TUSZ":
        cmd.extend(["--include=*.csv", "--include=*.csv_bi"])
    cmd.extend(["--exclude=*", "--prune-empty-dirs"])
    if args.estimate:
        cmd.append("--dry-run")
    root = args.data_dir.absolute()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    print(f"{dataset} {args.release} -> {root}", flush=True)
    _run([*cmd, f"{base}{directory}/{args.release}/", str(root) + "/"])
    if not args.estimate and not any(
        f.is_file() and f.suffix.lower() == ".edf" and PARTIAL not in f.parts
        for f in root.rglob("*")
    ):
        raise SystemExit("No EDF files found. Check the release and access with Temple.")


def _run(command):
    result = subprocess.run(command, check=False)
    if result.returncode:
        raise SystemExit(
            f"Temple rsync failed (exit {result.returncode}). Check the release, host key "
            "and SSH approval. Rerun the same command to resume. No import was started."
        )
