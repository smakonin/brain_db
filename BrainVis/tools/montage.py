"""Regenerate the illustrative 10–05 template with MNE 1.13.2, offline."""

import json
import math
from pathlib import Path

import mne


def project(x, y, z):
    # Approximate vertex axis through Cz. Azimuthal equidistant projection
    # with nose up, left hemisphere on the left, extending below the ears.
    x -= 0.0004
    y += 0.009167
    azimuth = math.atan2(-y, x)
    radius = math.atan2(math.hypot(x, y), z) / 2.16
    return [round(radius * math.cos(azimuth), 5), round(radius * math.sin(azimuth), 5)]


if __name__ == "__main__":
    positions = mne.channels.make_standard_montage("colin27_1005").get_positions()["ch_pos"]
    coords = {name.upper(): project(*xyz) for name, xyz in positions.items()}
    target = Path(__file__).resolve().parents[1] / "static" / "sensors.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(coords, sort_keys=True, indent=1) + "\n")
