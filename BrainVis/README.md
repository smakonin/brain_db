# Run BrainVis

BrainVis lets you find scans in your own `brain_db` installation, select channels and play the signal alongside source annotations. The viewer runs on the MariaDB host. A browser connects to Nginx at `/BrainVis/`. Nginx forwards that path to Gunicorn on `127.0.0.1:8975`. The GitHub Pages site serves the guide only.

[Source and installer](https://github.com/smakonin/brain_db/tree/main/BrainVis) · [Database setup](https://makonin.com/brain_db/server/) · [Dataset loaders](https://makonin.com/brain_db/loaders/) · [Database structure](https://makonin.com/brain_db/schema/)

## 1. Load the collections you want

Use the [server setup guide](https://makonin.com/brain_db/server/) and run one or more [loaders](https://makonin.com/brain_db/loaders/). The web service does not download or modify recordings. One public recording is enough to start.

For example, as the loader with `BRAIN_DATABASE_URL` and `BRAIN_SUBJECT_KEY` already set, run these commands from the repository root.

```bash
python load_eegmmi.py --download-only --sample
python load_eegmmi.py --input-file datasets/EEGMMI/S001/S001R04.edf --upload --release 1.0.0
```

The viewer accepts any subset of the following releases. The release name must match the import.

| Loader | Collection | Release |
|---|---|---|
| `load_eegmmi.py` | EEGMMI | `1.0.0` |
| `load_bciciv1.py` | BCICIV_1 | `2008-ascii-1000Hz` |
| `load_bciciv2a.py` | BCICIV_2a | `2008-gdf` |
| `load_bciciv2b.py` | BCICIV_2b | `2008-gdf` |
| `load_bciciv3.py` | BCICIV_3 | `2008-mat` |
| `load_bciciv4.py` | BCICIV_4 | `2008-mat` |
| `load_chbmit.py` | CHB-MIT | `1.0.0` |
| `load_sleep_edf.py` | Sleep-EDF | `1.0.0` |
| `load_hgd.py` | HGD | `gin-edf-snapshot` |
| `load_openbmi.py` | OpenBMI | `100542` |

**Review access before publishing.** This edition has no application login. Anyone who can reach the route can request signal samples and annotations. Choose the network boundary and source permissions accordingly. Restrict the site to your lab network or VPN if required. Use an existing HTTPS site for public internet access. The automatic installer below targets a plain HTTP virtual host.

The `public` label describes access to the original source. It is separate from the right to publish data. Only the exact ten releases above with the plain public default policy enter the views. A custom policy, expiry or other usage condition excludes that recording. Controlled datasets, including DEAP, DREAMER, SEED, TUEG and TUSZ, stay outside the views even if their tier is changed. No subject token, demographic columns, raw file paths, acquisition dates or free-text annotation details are served.

### Older imports marked restricted

Check the database before you change a policy. The optional migration targets only the previous empty restricted default. An explicit policy that consisted of the same single field has the same fingerprint. Leave those releases out if the restriction was intentional. For example, using an administrator's SQLAlchemy environment with `BRAIN_DATABASE_URL` already configured and permission to insert policies and update `recording.policy_id`, run the preview before applying a change.

```bash
python classify_public.py --dataset EEGMMI
python classify_public.py --dataset EEGMMI --apply
```

Repeat `--dataset` to select multiple collections. Omit it to consider all ten. Do not grant these migration privileges to the web reader. The normal loader account cannot change existing policy links. Finish older running imports first, or rerun the preview afterward to identify remaining old defaults.

## 2. Prepare the web host

These instructions target Ubuntu 24.04 with Python 3.12, systemd and MariaDB on the same server. Use a normal operator account with sudo access. Exit any separate loader shell. Run the commands from an up-to-date clone of [smakonin/brain_db](https://github.com/smakonin/brain_db). A standalone Python library installation does not include the web assets or installer.

```bash
sudo apt-get update
sudo apt-get install -y git nginx python3-venv curl
sudo systemctl enable --now nginx
sudo nginx -t
sudo mariadb brain_db -e "SELECT @@socket; SELECT COUNT(*) FROM recording;"
```

If you need a checkout, run `git clone https://github.com/smakonin/brain_db.git` and then `cd brain_db`. For an existing checkout, change to its root and run `git pull --ff-only` after reviewing local changes.

```bash
umask 077
mkdir -p "$HOME/.config/brainvis"
chmod 700 "$HOME/.config/brainvis"
python3 -m venv "$HOME/.venvs/brainvis"
"$HOME/.venvs/brainvis/bin/python" -m pip install -r BrainVis/requirements.txt
```

## 3. Create the read-only database connection once

Keep the option file out of the checkout. The provisioning command uses a MariaDB administrator’s local socket login. It creates four filtered views alongside the 14 data tables, grants a localhost-only account `SELECT` on those views and writes a new random reader password directly to a private file. The service never needs the loader’s subject key or database administrator login. If the server uses a different Unix socket, pass `--socket /absolute/path/to/mysqld.sock`.

```bash
reader="$HOME/.config/brainvis/reader.cnf"
sudo "$HOME/.venvs/brainvis/bin/python" -m BrainVis.provision --output "$reader" &&
sudo chown "$(id -u):$(id -g)" "$reader" &&
chmod 600 "$reader"
mariadb --defaults-file="$reader" -e "SELECT dataset,version,COUNT(*) AS scans FROM brainvis_scan GROUP BY dataset,version;"
```

Only continue when this list contains exactly the releases you plan to show. The first command deliberately refuses to overwrite a previous account, views or credential. The database administrator who creates the [SQL security definer views](https://mariadb.com/docs/server/server-usage/views/create-view) must retain access to the underlying data. MariaDB commits DDL individually. Review any partially created objects before retrying a failed provisioning step.

| View | What the viewer reads |
|---|---|
| `brainvis_scan` | Approved recording numbers, collection, release, synthetic flag and limited run metadata |
| `brainvis_channel` | Channel names, types, sample counts and calibration |
| `brainvis_event` | Annotation onsets, durations, action labels and selected marker codes |
| `brainvis_block` | Compressed sample blocks for approved scans only |

## 4. Test locally without changing Nginx

For a quick private preview, run the following command in the repository root on the database host. It stays in the foreground. Use **Ctrl+C** to stop it.

```bash
"$HOME/.venvs/brainvis/bin/gunicorn" --bind 127.0.0.1:8974 --threads 5 --timeout 150 --no-control-socket BrainVis.app:app
```

From another computer, substitute your operator login and hostname. Keep the SSH connection open and visit [the forwarded viewer](http://127.0.0.1:8974/BrainVis/) on that computer.

```bash
ssh -NT -L 127.0.0.1:8974:127.0.0.1:8974 operator@lab.example.edu
```

The preview and the installed service use different ports. No MariaDB port needs to be open to the browser.

## 5. Install the service and configure Nginx

Choose exactly one option. Run the installer as an ordinary user. It uses sudo only for the live installation. `--check` builds a temporary release, checks the unit file, runs an isolated copy of Nginx on loopback and requests a real waveform. It leaves the active site and services unchanged.

### Option A. Add BrainVis to an existing HTTP site

Locate the file for your hostname using `sudo nginx -T` on the server. Keep its contents private. The example assumes one `server` block, a single `server_name lab.example.edu` line and port 80. Substitute the actual site file. Do not create a competing server block for that same name.

```bash
python3 BrainVis/deploy/install.py --site /etc/nginx/conf.d/lab.conf --check
python3 BrainVis/deploy/install.py --site /etc/nginx/conf.d/lab.conf
```

### Option B. Create a new named HTTP site

Use this only when no virtual host already owns the chosen DNS name. Configure DNS separately. The installer creates `/etc/nginx/conf.d/brainvis.conf` and leaves other hosts alone.

```bash
python3 BrainVis/deploy/install.py --new-site lab.example.edu --check
python3 BrainVis/deploy/install.py --new-site lab.example.edu
```

Both options validate a real recording, back up existing configuration under `/var/backups/brainvis/`, copy a release to `/opt/brainvis/releases/` and switch the `current` symlink. The installer stores the reader file in `/etc/brainvis/reader.cnf` with mode 0600. The [systemd unit](https://github.com/smakonin/brain_db/blob/main/BrainVis/deploy/brainvis.service) uses a dynamic, unprivileged user and the [systemd credential directory](https://systemd.io/CREDENTIALS/). It binds Gunicorn only to `127.0.0.1:8975`.

Nginx receives one include inside the selected site. Before enabling the service at boot, the installer validates the configuration and checks the resulting route with the expected Host header. A failed activation restores the prior site and unit. Review the administrator’s backup directory and journal if the host itself cannot reload.

### HTTPS, complex sites and manually managed proxies

For a complex virtual host, configure the backend with your system administrator. Use the [service template](https://github.com/smakonin/brain_db/blob/main/BrainVis/deploy/brainvis.service) and [Nginx snippet](https://github.com/smakonin/brain_db/blob/main/BrainVis/deploy/brainvis.conf). The application expects the `/BrainVis/` prefix to survive [proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass). After the backend is running, copy the snippet once and include it inside the intended HTTPS server block.

```bash
sudo install -m 644 BrainVis/deploy/brainvis.conf /etc/nginx/snippets/brainvis.conf
```

```nginx
include /etc/nginx/snippets/brainvis.conf;
```

```bash
sudo nginx -t && sudo systemctl reload nginx
```

Do not expose the checkout, `datasets/`, a database port or an option file through a web root. If moving an existing HTTP site to HTTPS, keep the include in the serving block and handle HTTP redirects in the separate HTTP block.

## 6. Verify and use the viewer

Open `http://lab.example.edu/BrainVis/` with your own hostname and scheme. From the server, verify the service, the page and the collection counts. The first full catalogue can be slow while other jobs are writing data.

```bash
systemctl is-active brainvis nginx
curl -fsS http://127.0.0.1:8975/BrainVis/api/scans/start | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["dataset"],len(r["channels"]),len(r["events"]))'
curl -fsS -H 'Host: lab.example.edu' http://127.0.0.1/BrainVis/ -o /dev/null
curl -fsS http://127.0.0.1:8975/BrainVis/api/catalog | python3 -c 'import collections,json,sys; print(collections.Counter(s["dataset"] for s in json.load(sys.stdin)))'
```

For an independent signal check, run the following in the checkout as the operator who owns the reader file. It compares catalogue membership and, for one scan per visible release, checks the first waveform window across all channels and every annotation time against MariaDB. It prints counts only. It can take several minutes on a busy disk.

```bash
"$HOME/.venvs/brainvis/bin/python" -m BrainVis.verify --port 80 --host lab.example.edu
```

For a direct backend check omit the two options. For the preview use `--port 8974`. During an import the counts may change between the two reads. Wait for the import to settle before a final check.

Choose **Browse scans** and search by collection, scan number, task, channel count or annotation. **Explore datasets** lists an example from each collection first. Use `#42` or `scan 42` for an exact number. You can also sort by scan number, duration or number of annotations. Choose **Channels** to display up to 12 traces. Use the timeline to scrub through the full scan. Select a row under **Annotations** to go to its exact onset. A coloured interval has a supplied duration. A diamond is a point marker. Multiple intervals may overlap. An unlabelled scan has no inferred activity.

| Key | Action |
|---|---|
| K | Find a recording |
| Space | Play or pause |
| Left or right | Move one second |
| Shift + left or right | Step at the fastest channel’s sample rate |
| [ or ] | Previous or next annotation |
| J | Enter elapsed seconds or a time such as `00:04.200` |
| C | Choose channels |
| L | Loop the visible window |
| F | Toggle presentation mode |
| ? | Open the guide |

The link button copies a URL fragment containing the scan, time, window, gain and selected channels. It refers to the recording numbers of this installation. Rehearse with that same database. In presentation mode, scans of up to 24 MiB and 61 eight-second chunks load into the open tab. Wait for **Scan buffered** before relying on playback during a network interruption. A reload, a new scan or a new tab requires a server connection. For longer scans, **L** loops the window already in memory.

### Reading the signal

Signal blocks are calibrated with their stored gains and offsets. Electrical potentials use microvolts when convertible. MEG retains femtotesla. Channels without a source unit display `a.u.`. Every row is centred on its window median, and the numbers at the right show calibrated readings at the playhead. Use recording details to check each row’s scale. Auto scale includes all finite peaks. A single ± label next to the signal heading gives the half-range when all selected channels have a common scale. Lower manual gain when the row clips a peak. Missing samples break the trace. The browser keeps local extrema when it draws multiple samples in a single pixel.

The scalp map is an interpolated display of potential relative to the instantaneous average of mapped EEG electrodes. It uses a [standard 10–05 layout](https://mne.tools/stable/generated/mne.channels.make_standard_montage.html). It does not measure individual sensor positions or estimate neural sources. Bipolar montages, sparse recordings, ECoG and MEG use channel readings instead. Hover or tap an electrode to see its referenced voltage. Use the source link in recording details for interpretation and citation.

## Updates and troubleshooting

- **New recordings** are included after an eligible loader transaction commits. Allow a minute for catalogue refresh, then reload the browser. Restart the service if you replace an existing database or change a recording in place.
- **Upgrade** with `git pull --ff-only` and repeat the installer with `--site`. For a site first created with `--new-site`, use `--site /etc/nginx/conf.d/brainvis.conf`. Updating the checkout alone does not change the installed snapshot.
- **No scans** means the views have no eligible release or the connection failed. Compare the release and policy with step 1 and run the reader query in step 3. Keep controlled data excluded.
- **404** can mean the wrong hostname, the wrong case in `/BrainVis/`, a missing include or an unavailable scan. Compare the direct backend and Nginx checks.
- **502 or 503** warrants checking `sudo systemctl status brainvis` and `sudo journalctl -u brainvis --since '15 minutes ago'`. Check the MariaDB socket, the local credential and port 8975. Keep credentials and server logs private.
- **Disable the viewer** by removing only the BrainVis include from your selected Nginx site, validating and reloading Nginx, then running `sudo systemctl disable --now brainvis`. Leave the data tables intact.

## Credits

BrainVis is distributed with [brain_db under the MIT licence](https://github.com/smakonin/brain_db/blob/main/LICENSE). Source recordings retain their own terms. The app serves local copies of [Manrope](https://github.com/google/fonts/tree/main/ofl/manrope) and [DM Mono](https://github.com/google/fonts/tree/main/ofl/dmmono) under the SIL Open Font License. The [Lucide](https://lucide.dev/license) icon subset and MNE-Python template have their own notices under [static/assets](https://github.com/smakonin/brain_db/tree/main/BrainVis/static/assets). To regenerate the projection with MNE 1.13.2 use `python BrainVis/tools/montage.py`.
