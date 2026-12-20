"""Create the four filtered MariaDB views and a loopback-only reader once.

Run as a database administrator from the repository root. Never run the web
application with this connection. MariaDB DDL statements commit individually.
"""

import argparse
import os
import secrets
from pathlib import Path

import pymysql

from brain_import.access import PUBLIC_RELEASES, policy_fingerprint

ACCOUNT = "'brainvis_read'@'localhost'"
DEFAULT_CONFIG = Path("~/.config/brainvis/reader.cnf").expanduser()
SOCKET = "/run/mysqld/mysqld.sock"


def definitions(cursor):
    # Filter here, below the HTTP layer. Even direct SELECT on a view is scoped.
    pairs = ", ".join(cursor.mogrify("(%s,%s)", item) for item in PUBLIC_RELEASES.items())
    fingerprint = policy_fingerprint({"access_tier": "public"})
    return {
        "brainvis_scan": f"""
            SELECT r.recording_id, d.acronym AS dataset, dr.version,
                   r.origin = 'synthetic' AS synthetic,
                   CASE WHEN d.acronym='EEGMMI' AND r.run_code REGEXP '^[0-9]{{1,2}}$'
                        THEN r.run_code END AS run_no,
                   CASE WHEN r.partition_code IN
                        ('calib','eval','evaluation','train','test')
                        THEN r.partition_code END AS partition_code,
                   CASE WHEN r.reference IN ('bipolar','left mastoid','nasion')
                        THEN r.reference END AS ref
            FROM recording r JOIN dataset_release dr USING (release_id)
            JOIN dataset d USING (dataset_id) JOIN use_policy p USING (policy_id)
            WHERE (BINARY d.acronym, BINARY dr.version) IN ({pairs})
              AND BINARY p.access_tier='public' AND p.fingerprint='{fingerprint}'
              AND p.expires_utc IS NULL AND p.dua IS NULL AND p.licence IS NULL
              AND p.retention IS NULL AND p.consent_scope IS NULL
              AND p.deidentification IS NULL""",
        "brainvis_channel": """
            SELECT c.recording_id, c.ordinal, c.mapped_label, c.channel_type,
                   c.fs_hz, c.unit, c.gain, c.`offset`, c.n_samples
            FROM channel c JOIN brainvis_scan s USING (recording_id)""",
        "brainvis_event": """
            SELECT a.recording_id, a.ordinal, a.onset_s, a.duration_s, t.label,
                   CASE WHEN a.source_code REGEXP '^(T[012]|[0-9]{1,5}|-1)$'
                        THEN a.source_code END AS code
            FROM annotation a JOIN brainvis_scan s USING (recording_id)
            LEFT JOIN action t USING (action_id)""",
        "brainvis_block": """
            SELECT b.recording_id, b.ordinal, b.first_sample, b.n_samples,
                   b.dtype, b.payload
            FROM signal_block b JOIN brainvis_scan s USING (recording_id)""",
    }


def install(connection, destination, socket=SOCKET):
    if destination.exists() or not destination.is_absolute() or not Path(socket).is_absolute():
        raise ValueError("Supply a new absolute client file and a local socket path")
    with connection.cursor() as cursor:
        cursor.execute("SELECT DATABASE()")
        if cursor.fetchone()[0] != "brain_db":
            raise ValueError("Select brain_db before installing")
        views = definitions(cursor)
        cursor.execute("SELECT 1 FROM mysql.user WHERE user='brainvis_read'")
        if cursor.fetchone():
            raise ValueError("Reader already exists. Check its grants before proceeding.")
        cursor.execute(
            """SELECT table_name FROM information_schema.tables
                          WHERE table_schema=DATABASE() AND table_name IN %s""",
            (tuple(views),),
        )
        if cursor.fetchone():
            raise ValueError("Refusing to overwrite existing BrainVis objects")
        for name, select in views.items():
            cursor.execute(f"CREATE ALGORITHM=MERGE SQL SECURITY DEFINER VIEW {name} AS {select}")
        destination.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        password = secrets.token_hex(32)
        with os.fdopen(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(
                f"[client]\nuser=brainvis_read\npassword={password}\n"
                f"socket={socket}\ndatabase=brain_db\n"
            )
        cursor.execute(f"CREATE USER {ACCOUNT} IDENTIFIED BY %s", (password,))
        for name in views:
            cursor.execute(f"GRANT SELECT ON brain_db.{name} TO {ACCOUNT}")
    print("Installed four filtered views and a local read-only account.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--admin", default="root", help="MariaDB administrator using socket authentication"
    )
    parser.add_argument("--socket", default=SOCKET)
    parser.add_argument("--output", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    with pymysql.connect(
        unix_socket=args.socket, user=args.admin, database="brain_db", autocommit=True
    ) as conn:
        install(conn, args.output.expanduser(), args.socket)
