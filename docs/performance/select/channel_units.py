"""Display the units declared in the benchmark snapshot without rescaling."""


def unit_label(channel):
    if channel["calibration"] == "uncalibrated separator":
        return "Uncalibrated"
    # ID+M-E is the EDF marker field's dimension string, not a physical unit.
    labels = {"uV": "µV", "DegC": "°C", "ID+M-E": "Marker code", "": "Unspecified"}
    return labels.get(channel["unit"], channel["unit"])
