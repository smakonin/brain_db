# Migration and duplication

You can move a populated `brain_db` to another server **without downloading or importing the EEG datasets again**. A duplicate is an independent snapshot. A migration switches the applications and writers to the new server. Neither procedure keeps two servers synchronized.

!!! tip "Fun fact · How much time could you save?"
    Moving all **14 datasets** in 24 hours could save **about 116 hours** — nearly five days. Downloading everything first would take about **39 hours**, followed by **101 hours** to import **85,210 recordings**. That’s **140 hours** to rebuild from scratch.

    At SFU, TUEG took 32 hours 34 minutes to download and TUSZ took 58 minutes. The [other 12 datasets](benchmarks.md#dataset-imports) would take about 5½ hours at TUEG’s average download speed of 15 MB/s. Import time includes about 75 hours for TUEG with four workers at 6.5 MB/s.

    We started importing TUEG while it was downloading at SFU. If the entire TUEG download overlaps with importing at the same rate, a 24-hour migration could still save **about 83 hours**.

!!! warning "Keep InnoDB files together"
    Copying a live `/var/lib/mysql/brain_db/` directory, even through a bind mount, can leave the destination with inconsistent tables and missing InnoDB state. For a physical copy, take and prepare a complete backup using [MariaDB Backup](https://mariadb.com/docs/server/server-usage/backup-and-restore/mariadb-backup/full-backup-and-restore-with-mariadb-backup).

## Choose the scope

| Goal | Recommended method | What moves |
| --- | --- | --- |
| Duplicate a large, dedicated MariaDB server | [Physical backup](#a-copy-a-dedicated-instance) | All databases, system tables, accounts, grants and views |
| Copy only `brain_db` from a shared server | [Logical export](#b-copy-only-brain_db) | The 14 project tables, including signals, annotations, access policies and audit history |
| Change disks on the same host | [Storage relocation](#move-storage-on-the-same-host) | The existing instance keeps its connection settings |

For a multi-terabyte collection, a physical restore avoids replaying SQL for every signal block. Use it only when the entire instance may be copied and the destination is dedicated to the restore. Use a logical export if another application shares either server.

## Before copying

1. **Confirm authorization.** Check every dataset agreement for the receiving institution, host, users, storage location and retention period. A full copy includes restricted recordings even when BrainVis hides them. If any collection cannot move, stop and design an approved subset. The [software licence](licence.md) does not grant access to the data.
2. **Prepare both hosts.** These Bash examples assume Ubuntu 24.04 and MariaDB 10.11 with local administrative socket access. Use matching server and backup-tool versions for a physical copy. Follow [Install and load](server.md) for prerequisites. Skip schema installation and dataset loading on the destination. Keep it isolated from clients, scheduled jobs and replication until verified.
3. **Plan capacity.** Use encrypted, access-controlled staging storage outside the repository. Allow space for the backup, transfer archive, restored files, logs and future growth. A physical transfer below can require three copies on the destination. A logical dump using hexadecimal BLOBs can be much larger than the database before compression. Verify an independent, restorable backup before changing either server.
4. **Freeze the source for comparison.** Finish imports and resolve outstanding exceptions. Pause all application writers, schema changes and scheduled tasks. Record the Git revision and save the [verification results](#verify-the-copy) privately. Keep writers paused through cutover for a migration. For a duplicate, resume them after capturing a consistent backup and matching baseline.

On the **source**, check where the files actually reside. The schema can be on a different filesystem from its parent.

```bash
sudo mariadb -e "SELECT VERSION(), @@datadir, @@port, @@innodb_page_size;"
sudo findmnt -T /var/lib/mysql
sudo findmnt -T /var/lib/mysql/brain_db
sudo du -sh /var/lib/mysql /var/lib/mysql/brain_db
df -h /var/lib/mysql /srv
```

Adjust paths for your installation. Check separate mounts individually. Confirm that externally stored tablespaces, encryption keys and plugins are covered by the recovery plan. For nonstandard layouts, consult the DBA before proceeding.

## A. Copy a dedicated instance

### Create and prepare the backup on the source

Use a fresh directory on an approved staging volume. Install `mariadb-backup` on both hosts. Use a dedicated administrative shell for each block with `set -e`. If a command fails, stop and inspect the error before continuing.

```bash
set -euo pipefail
umask 077
sudo apt-get install mariadb-backup
sudo mariadb-backup --version
stage=/srv/brain-transfer
sudo mkdir -m 700 "$stage"
sudo chown "$(id -u):$(id -g)" "$stage"
cd "$stage"
sudo mariadb-backup --user=root --backup --target-dir="$stage/full"
sudo mariadb-backup --prepare --target-dir="$stage/full"
sudo tar --sparse -cf - -C "$stage/full" . > instance.tar
sha256sum instance.tar > instance.tar.sha256
```

Check that backup and preparation both finished successfully. Preparing the backup applies the changes needed to make the copied files consistent. Keep the prepared copy until the destination passes verification.

### Transfer the archive

On the **destination**, create a fresh private staging directory owned by the SSH transfer account. These examples use the same administrator for transfer and restore.

```bash
sudo mkdir -m 700 /srv/brain-transfer &&
sudo chown "$(id -u):$(id -g)" /srv/brain-transfer
```

On the **source**, replace the example SSH destination. Verify the host key through a trusted channel. Rerun the same rsync command after an interrupted transfer.

```bash
cd /srv/brain-transfer
rsync -t --partial --info=progress2 -e ssh instance.tar instance.tar.sha256 \
  admin@destination.example.org:/srv/brain-transfer/
```

### Restore on the destination only

!!! danger "Use a fresh, dedicated destination"
    The following example stops MariaDB. It assumes the default data directory is an ordinary directory with no nested mounts, bind mounts, symlinks or external tablespaces. Check the host, storage and configured path first. If the target has existing data or a custom layout, stop here. Ask the DBA to provision an empty destination with the correct mount dependencies.

```bash
hostname
sudo mariadb -e "SELECT VERSION(), @@datadir, @@innodb_page_size;"
sudo findmnt -T /var/lib/mysql
findmnt -rn -o TARGET | grep '^/var/lib/mysql/' || true
```

After confirming the destination, check the archive before stopping MariaDB. Keep the initialized directory for recovery. MariaDB requires an empty data directory for [copy-back](https://mariadb.com/docs/server/server-usage/backup-and-restore/mariadb-backup/full-backup-and-restore-with-mariadb-backup).

```bash
set -euo pipefail
cd /srv/brain-transfer
sha256sum -c instance.tar.sha256
sudo mkdir -m 700 full
sudo tar -xf instance.tar -C full
test "$(sudo mariadb -Nse 'SELECT @@datadir')" = /var/lib/mysql/
test ! -L /var/lib/mysql
if findmnt -rn -o TARGET | grep -E '^/var/lib/mysql(/|$)' >/dev/null; then exit 1; fi
sudo test ! -e /var/lib/mysql.before-brain-restore
sudo systemctl stop mariadb
test "$(systemctl show mariadb -p ActiveState --value)" = inactive
sudo mv -T /var/lib/mysql /var/lib/mysql.before-brain-restore
sudo install -d -o mysql -g mysql -m 750 /var/lib/mysql
sudo mariadb-backup --copy-back --target-dir="$PWD/full"
sudo chown -R mysql:mysql /var/lib/mysql
sudo systemctl start mariadb
sudo systemctl is-active mariadb
```

If startup fails, keep clients disconnected. Inspect `sudo journalctl -u mariadb -n 100` locally. Preserve the failed restore separately. An administrator can restore the original complete destination directory with MariaDB stopped. Never mix individual files from the two copies.

## B. Copy only brain_db

Use [mariadb-dump](https://mariadb.com/docs/server/clients-and-utilities/backup-restore-and-import-clients/mariadb-dump) on the **source**. Check the [table list](tables.md) against your installation. This command names the project tables explicitly so it excludes BrainVis views and unrelated databases. Review any custom tables, triggers, routines and events separately. The consistent snapshot assumes InnoDB tables and no concurrent DDL.

```bash
set -euo pipefail
umask 077
sudo mkdir -m 700 /srv/brain-transfer
sudo chown "$(id -u):$(id -g)" /srv/brain-transfer
cd /srv/brain-transfer
sudo mariadb-dump --single-transaction --quick --hex-blob \
  --skip-add-drop-table --skip-triggers brain_db \
  dataset dataset_release use_policy subject action experiment recording \
  split_member channel electrode annotation audit_log channel_electrode signal_block \
  | gzip -1 > brain_db.sql.gz
sha256sum brain_db.sql.gz > brain_db.sql.gz.sha256
```

Create the private destination staging directory as in [Transfer the archive](#transfer-the-archive). From the source, send the SQL archive and checksum.

```bash
cd /srv/brain-transfer
rsync -t --partial --info=progress2 -e ssh brain_db.sql.gz brain_db.sql.gz.sha256 \
  admin@destination.example.org:/srv/brain-transfer/
```

On the **destination**, use a compatible MariaDB client. The following command stops if `brain_db` already exists. If a restore fails partway through, keep that database isolated and investigate before retrying with a fresh empty target.

```bash
set -euo pipefail
cd /srv/brain-transfer
sha256sum -c brain_db.sql.gz.sha256
sudo mariadb -e "CREATE DATABASE brain_db CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;"
gzip -dc brain_db.sql.gz | sudo mariadb brain_db
```

## Verify the copy

Run these queries on the frozen source and restored destination as an administrator. Compare the exact results for each release. Counts depend on your installed collections.

```sql
USE brain_db;
SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'
ORDER BY TABLE_NAME;

SELECT d.acronym, dr.version, p.access_tier,
       COUNT(*) AS recordings, COUNT(DISTINCT r.subject_id) AS subject_codes
FROM recording r JOIN dataset_release dr USING (release_id)
JOIN dataset d USING (dataset_id) JOIN use_policy p USING (policy_id)
GROUP BY d.acronym, dr.version, p.access_tier
ORDER BY d.acronym, dr.version, p.access_tier;

SELECT COUNT(*) AS channels, SUM(n_samples) AS samples FROM channel;
SELECT COUNT(*) AS annotations FROM annotation;
SELECT COUNT(*) AS audit_entries FROM audit_log;
```

For a deeper comparison, schedule this potentially long scan on both hosts. The sample total should agree with the channel total. A transfer checksum alone cannot confirm that the restored samples are readable.

```sql
SELECT COUNT(*) AS blocks, SUM(n_samples) AS samples,
       SUM(OCTET_LENGTH(payload)) AS compressed_bytes
FROM brain_db.signal_block;
```

Use the [Python library](windows.md) to compare the same recording IDs, channels and time ranges on both servers. Include the start and end of recordings from several releases. Compare decoded values, sampling frequencies, units and annotation times. Keep any clinical output private.

## Set up BrainVis on the database server

Run these steps on the **destination computer that runs MariaDB**. The browser connects to Nginx at `/BrainVis/`. Nginx forwards requests to Gunicorn on `127.0.0.1:8975`. BrainVis reads the local database through a Unix socket. Leave ports 3306 and 8975 closed to external clients.

!!! warning "Decide who can reach the viewer"
    This version has no application login. Restrict access to the approved network or VPN before enabling the route. Use [the HTTPS instructions](brainvis.md#https-complex-sites-and-manually-managed-proxies) for an internet-facing site. The automatic installation below targets a private HTTP site.

### Prepare the destination

Use a normal operator account with sudo access. Run the following from the root of a trusted `smakonin/brain_db` checkout. If needed, follow [Install and load](server.md) to clone the repository. A restored database already has recordings, so skip the dataset loaders.

```bash
sudo apt-get update
sudo apt-get install -y nginx python3-venv curl
sudo systemctl enable --now nginx
sudo nginx -t
sudo mariadb brain_db -e "SELECT @@socket;
  SELECT TABLE_NAME, DEFINER FROM information_schema.VIEWS
    WHERE TABLE_SCHEMA='brain_db';
  SELECT User, Host FROM mysql.user WHERE User='brainvis_read';"
umask 077
mkdir -p "$HOME/.config/brainvis"
chmod 700 "$HOME/.config/brainvis"
reader="$HOME/.config/brainvis/reader.cnf"
python3 -m venv "$HOME/.venvs/brainvis"
"$HOME/.venvs/brainvis/bin/python" -m pip install -r BrainVis/requirements.txt
```

### Configure the local reader

Keep this shell open so `$reader` points to the private option file. Choose the path that matches the inspection above.

**Fresh setup or logical restore.** If the four BrainVis views, reader account and option file are all absent, run the following once. For a nonstandard socket, append `--socket /actual/socket/path` to the provisioning command.

```bash
sudo "$HOME/.venvs/brainvis/bin/python" -m BrainVis.provision --output "$reader" &&
sudo chown "$(id -u):$(id -g)" "$reader" &&
chmod 600 "$reader"
```

**Physical clone with an existing reader.** Skip provisioning. Check the view definers and run `sudo mariadb -e "SHOW GRANTS FOR 'brainvis_read'@'localhost';"`. The reader should only have SELECT access to the four filtered views. Have the DBA issue a destination-specific credential and store it in `$reader` with these settings. Replace the placeholder locally using a secure editor. The file must belong to the operator and have mode 0600. Changing the password on the isolated clone leaves the source account unchanged.

```ini
[client]
user=brainvis_read
password=REPLACE_WITH_DESTINATION_READER_PASSWORD
database=brain_db
socket=/run/mysqld/mysqld.sock
```

If only some objects exist, stop and have the DBA reconcile the account, grants and views. The provisioner refuses to overwrite them. Keep the loader key and administrative credentials out of BrainVis.

### Verify access before starting the service

Run both checks using the destination reader. Confirm that the list contains at least one scan and only the [approved releases](brainvis.md#1-load-the-collections-you-want). The second query must return zero. Check the administrator queries in the next section as well.

```bash
mariadb --defaults-file="$reader" -e "
  SELECT dataset, version, COUNT(*) AS scans FROM brainvis_scan GROUP BY dataset, version;
  SELECT COUNT(*) AS controlled FROM brainvis_scan
    WHERE dataset IN ('DEAP','DREAMER','SEED','TUEG','TUSZ');"
```

### Install and test the web service

Replace `lab.example.edu` with the destination DNS name. Choose **one** of the following commands in the same Bash shell.

- For an existing single-host HTTP site, set `site=(--site /etc/nginx/conf.d/lab.conf)` using the actual site file.
- For an unused hostname that already resolves to this server, set `site=(--new-site lab.example.edu)`.

Run the installer as the operator. The first pass checks a real waveform through a temporary Nginx instance. Only proceed with installation if the check succeeds.

```bash
python3 BrainVis/deploy/install.py "${site[@]}" --check &&
python3 BrainVis/deploy/install.py "${site[@]}"
sudo nginx -t
systemctl is-active mariadb brainvis nginx
curl -fsS -H 'Host: lab.example.edu' http://127.0.0.1/BrainVis/api/scans/start >/dev/null &&
echo 'BrainVis scan API responded'
```

Open `http://lab.example.edu/BrainVis/` from an authorized computer. Select a known scan, play a signal and check its annotations. If you see HTTP 502, check `systemctl status brainvis` and `sudo journalctl -u brainvis -n 50` privately. See [Run BrainVis](brainvis.md) for upgrades, HTTPS and troubleshooting.

## Reconnect applications and manage access

- **Accounts.** A physical restore includes the source database accounts. Review grants, view definers and credentials before allowing connections. A logical restore requires new grants. Follow [Install and load](server.md) to create only the accounts the new host needs.
- **Imports.** Keep the original subject key in separate protected storage. Provision it securely only on an authorized writer that will continue the same import history. A newly generated key changes subject tokens and duplicate detection. A read-only analysis host does not need this key.
- **BrainVis.** After [local setup](#set-up-brainvis-on-the-database-server), run these checks as an administrator. Keep public access disabled until the first query returns zero and the release list matches the approved list.
- **Files outside MariaDB.** Repository code, source EDF archives, loader checkpoints, web services and host configuration require separate handling. Avoid copying private SSH keys or starting a second loader from a stale checkpoint.

```sql
SELECT COUNT(*) AS unexpected_public_recordings
FROM brain_db.brainvis_scan s
JOIN brain_db.recording r USING (recording_id)
JOIN brain_db.use_policy p USING (policy_id)
WHERE p.access_tier <> 'public' OR s.dataset IN ('TUEG','TUSZ','DEAP','DREAMER','SEED');

SELECT dataset, version, COUNT(*) AS visible_recordings
FROM brain_db.brainvis_scan GROUP BY dataset, version ORDER BY dataset, version;
```

**For a duplicate**, give analysts read-only accounts and label the snapshot date. Later imports on the original server do not appear on the copy.

**For a migration**, update the [Python connection](install.md), loader and BrainVis settings. Keep the old host fenced from writes. Test a known recording with each client before reopening writes. If validation fails before any new writes, point clients back to the original. After new writes, reconcile changes before reverting. Record the cutover time, inventory, checksums and verification outcome. Retain or dispose of staging files and old copies according to the approved retention plan.

## Move storage on the same host

A storage move keeps the same MariaDB instance. For an existing data volume or bind mount, document the real source and target paths, make a verified independent backup and schedule downtime for all database users. Stop writers and MariaDB cleanly before any offline file copy. Preserve ownership, permissions and filesystem attributes. Compare file contents before changing mounts.

Configure the [mount dependency](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html) so MariaDB cannot start against an empty underlying directory. Verify the mounted path before startup and again after a planned reboot. Repeat the database and application checks above. Keep the original volume until recovery and backup coverage have been verified.
