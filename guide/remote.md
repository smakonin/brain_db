# Read EEG remotely with Python

Run this example on your workstation to read a real recording from SFU’s `brain_db` through BrainVis. The script lists the datasets available to the viewer and reads the first two seconds of EEGMMI run 04. You need Python with NumPy and SciPy. No database login, local MariaDB installation or `BRAIN_DATABASE_URL` setting is required.

[Download remote_eeg.py](remote_eeg.py){ .md-button .md-button--primary download="remote_eeg.py" }
[View the Python source](https://github.com/smakonin/brain_db/blob/main/examples/remote_eeg.py)

## Run it on your workstation

1. Connect to the SFU campus network or SFU VPN. Check that [SFU BrainVis](http://ensc-mcl-39.engineering.sfu.ca/BrainVis/) opens in your browser.
2. Save `remote_eeg.py` in your project folder. In Terminal, open that folder and activate your usual Python environment. If you installed `brain_db`, you already have both dependencies. Otherwise run `python -m pip install numpy scipy`.
3. Run the script in that environment.

```bash
python remote_eeg.py
```

On macOS or Linux, you can also download and run the example from the terminal with one command.

```bash
curl -fLO https://makonin.com/brain_db/remote_eeg.py && python remote_eeg.py
```

After the dataset list, expect these two lines.

```text
EEGMMI run 04 | C3, Cz, C4 | 0–2 s | 128 Hz | µV
(3, 256)
```

## Use the samples in your own script

Save this code beside `remote_eeg.py` in a different file, such as `python_file.py`. Each row contains 256 voltage samples in microvolts. The rows are C3, Cz and C4 in that order.

```python
from remote_eeg import read_eeg

data = read_eeg()
print(data.shape)       # (3, 256)
print(data[1, :5])      # First five samples from Cz, in microvolts
```

BrainVis sends the first eight seconds at the original sampling rate. The script selects the three channels by name, takes the first two seconds and resamples to 128 Hz when needed. The rest of the recording stays on the server.

## If you tried the localhost example

On a Mac, `localhost` points to your Mac. The path `/run/mysqld/mysqld.sock` belongs to a Linux database server. A missing socket can produce PyMySQL error 2003. Run `remote_eeg.py` instead. It ignores any previous database URL.

This example uses the read-only BrainVis service over HTTP on the SFU network. It needs no password and only sees the recordings available in the viewer. Never send credentials to this URL. For the full `BrainDB` interface, see [direct database access](install.md#read-a-real-database).
