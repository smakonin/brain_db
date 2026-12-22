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
        "documentation": "Dataset manual",
        "loader": "Loader assumption",
        "unknown": "No scale confirmed",
    }.get(source, source.replace("_", " ").capitalize())
