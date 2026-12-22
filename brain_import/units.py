"""Evidence for native units, shared by readers and the metadata migration."""

from functools import wraps

EDF = {"EEGMMI", "HGD", "CHB-MIT", "Sleep-EDF", "TUEG", "TUSZ"}
GDF = {"BCICIV_2a", "BCICIV_2b"}
DEAP_MANUAL = ("https://web.archive.org/web/20231030222856/"
               "https://www.eecs.qmul.ac.uk/mmv/datasets/deap/readme.html#prep")
REFERENCES = {
    "BCICIV_1": "https://www.bbci.de/competition/iv/desc_1.html",
    "BCICIV_4": "https://www.bbci.de/competition/iv/desc_4.pdf",
    "DREAMER": "https://doi.org/10.1109/JBHI.2017.2688239",
    "DEAP": DEAP_MANUAL,
    "SEED": "https://bcmi.sjtu.edu.cn/home/seed/seed.html",
}

# The collaborator confirmed the continuous x field. The 0.1 µV resolution
# is already represented in the MAT values, so all three retain unit gain.
OPENBMI_DATASET = "https://doi.org/10.5524/100542"
OPENBMI_UNITS = {
    "x": ("collaborator", "verified",
          "https://github.com/PatternRecognition/OpenBMI/issues/53#issuecomment-814588946"),
    "rest": ("acquisition", "inferred", OPENBMI_DATASET),
    "EMG": ("moabb", "inferred",
            "https://github.com/NeuroTechX/moabb/blob/5b9fa1eb9a2eea0015ab7a39136c39ecbebaed40/"
            "moabb/datasets/Lee2019.py#L148-L172"),
}


def evidence(dataset, kind, unit, *, gsr=False):
    """Return the native label, source, confidence and reference. Never rescale."""
    ref = REFERENCES.get(dataset)
    if dataset in EDF or dataset == "EDF":
        status = "verified" if unit and unit.strip() and unit != "ID+M-E" else "unknown"
        return unit, "file_header", status, "EDF signal header (physical dimension)"
    if dataset in GDF or dataset == "GDF":
        if unit == "V" and kind in {"EEG", "EOG"}:
            return unit, "decoder", "verified", "https://mne.tools/stable/documentation/implementation.html"
    if dataset == "BCICIV_1" and kind == "EEG" and unit == "uV":
        return unit, "documentation", "verified", ref
    if dataset == "BCICIV_3" and kind == "MEG" and unit == "fT":
        return unit, "file_header", "verified", "MAT Info.MEGChannelsSpec"
    if dataset == "DEAP" and gsr and kind == "GSR" and unit in (None, "Ohm"):
        # Channel 37 in the preprocessed release. The mirror has no unit header.
        return "Ohm", "documentation", "inferred", ref
    return unit, "unknown", "unknown", ref


def with_units(dataset):
    """Attach evidence to reader output before preview, metrics or storage."""
    def decorate(reader):
        @wraps(reader)
        def read(*args, **kwargs):
            for rec in reader(*args, **kwargs):
                for ordinal, ch in enumerate(rec.channels):
                    if (ch.unit_source, ch.unit_confidence, ch.unit_reference) != ("unknown", "unknown", None):
                        continue
                    ch.unit, ch.unit_source, ch.unit_confidence, ch.unit_reference = evidence(
                        dataset, ch.kind, ch.unit,
                        gsr=ordinal == 36 and ch.name == "GSR" and ch.hz == 128,
                    )
                yield rec
        return read
    return decorate
