"""Display the units declared in the benchmark snapshot without rescaling."""


def unit_label(channel):
    if channel["calibration"] == "uncalibrated separator":
        return "Uncalibrated"
    # ID+M-E is the EDF marker field's dimension string, not a physical unit.
    labels = {"uV": "µV", "DegC": "°C", "Ohm": "Ω", "ID+M-E": "Marker code", "": "Unspecified"}
    return labels.get(channel["unit"], channel["unit"])


def source_label(channel):
    """Describe the evidence, including the document checked for unknown units."""
    source = channel["unit_source"]
    if source == "file_header":
        return channel["unit_reference"] or "File header"
    return {
        "decoder": "MNE decoder",
        "collaborator": "OpenBMI collaborator",
        "acquisition": "Shared acquisition and resolution",
        "moabb": "MOABB reader",
        "documentation": "Dataset manual",
        "loader": "Loader assumption",
        "unknown": "No scale confirmed",
    }.get(source, source.replace("_", " ").capitalize())


def signal_label(channel):
    if channel["dataset"] == "OpenBMI":
        return {("task", "EEG"): "Task EEG", ("rest", "EEG"): "Resting EEG",
                ("task", "EMG"): "EMG"}[channel["signal_scope"], channel["channel_type"]]
    return channel["channel_type"]
