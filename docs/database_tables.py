"""Plain-language table guide in the order used in the database paper."""

from html import escape

from brain_import.schema import schema


# Each entry explains one row, followed by a meaning and an example for each field.
TABLES = {
    "dataset": (
        "One row names a collection of data. For example, EEGMMI is a collection of "
        "recordings of people moving or imagining a movement. Look here for the name "
        "to use in a search and the reference to cite in a paper.",
        {
            "dataset_id": ("The number the database uses to identify this collection.", "7"),
            "acronym": ("The unique short name used in searches and loader commands.", "EEGMMI"),
            "title": ("The full name of the collection.", "EEG Motor Movement/Imagery Dataset"),
            "citation_doi": ("The permanent identifier (DOI) of the work to cite.", "10.13026/C28G6P"),
        },
    ),
    "dataset_release": (
        "A provider can correct files or add recordings without changing the name of the "
        "[dataset](#dataset). Each row identifies one published version or snapshot. Use the version "
        "when you need to repeat an analysis with the same source data.",
        {
            "release_id": ("The number that identifies this particular release.", "12"),
            "dataset_id": ("The collection this release belongs to.", "7"),
            "version": ("The provider’s version number or the name given to the snapshot.", "1.0.0"),
            "source_url": ("The web address where the provider describes or distributes the release.", "https://physionet.org/content/eegmmidb/1.0.0/"),
        },
    ),
    "subject": (
        "One row represents a participant within a dataset. Recordings made on different "
        "days can belong to the same participant. The loader uses a coded identifier so "
        "that it can group these recordings without storing a name. A person in two "
        "datasets can have two different codes.",
        {
            "subject_id": ("The internal number shared by this participant’s recordings.", "31"),
            "subject_token": ("A unique code derived from the dataset, the original participant code and a private key.", "A 64-character code"),
            "sex_code": ("The source’s code for sex, if collected. The current loaders leave this empty.", "Not recorded"),
            "gender_code": ("The source’s separate code for gender, if collected. The current loaders leave this empty.", "Not recorded"),
        },
    ),
    "recording": (
        "Start here to find one stretch of recorded activity. This row tells you which "
        "[release](#dataset_release) supplied it, which [participant](#subject) it "
        "belongs to and which [conditions of use](#use_policy) apply. A file can contain "
        "several recordings. For example, one "
        "OpenBMI file contains separate training, testing and rest periods.",
        {
            "recording_id": ("The number shared by this recording’s channels, readings and events.", "105"),
            "release_id": ("The exact dataset version used for this recording.", "12"),
            "subject_id": ("The participant who contributed the recording.", "31"),
            "policy_id": ("The conditions that apply to this recording.", "2"),
            "identity_key": ("A code the loader uses to recognize a recording it has already imported.", "A 64-character code"),
            "source_sha256": ("A checksum of the input files. It lets the loader detect a change to the signals or their accompanying files.", "A 64-character checksum"),
            "origin": ("Whether the signal came from a person or was generated artificially.", "human"),
            "session_code": ("The source’s label for a visit or recording session.", "Visit 1"),
            "run_code": ("The source’s label for one run within a session.", "04"),
            "part": ("The part of the source that produced this recording. It can distinguish trials or periods in the same file.", "04"),
            "partition_code": ("The group assigned by the data provider, such as training or testing. An experiment can define its own groups separately.", "train"),
            "age_band": ("An age range at the time of recording, if available. The current loaders leave it empty.", "Not recorded"),
            "reference": ("The point or combination of electrodes against which voltages were measured.", "Linked mastoids"),
            "filters": ("Processing applied to the recording, such as removing frequencies outside a chosen range.", "Band-pass, 1–40 Hz"),
            "line_hz": ("The frequency of the local electrical supply, which can introduce interference.", "60 Hz"),
            "details": ("Extra facts about this recording, stored as named values in JSON.", "Montage name"),
            "reader_version": ("The version of the software reader that interpreted the source file.", "1.0"),
        },
    ),
    "channel": (
        "A channel is one signal measured over time. A recording with 64 channels has "
        "64 rows here. The EEGMMI reader keeps the original name `C3..` and also calls "
        "it `C3` so that you can search across collections. Check each channel’s "
        "sampling rate, unit and calibration before comparing its values.",
        {
            "recording_id": ("The recording containing this channel.", "105"),
            "ordinal": ("The channel’s position in this recording, counting from zero. Position 8 is the ninth channel.", "8"),
            "source_label": ("The exact channel name supplied by the source.", "C3.."),
            "mapped_label": ("The name used to select the channel in a search.", "C3"),
            "channel_type": ("The kind of signal measured, such as brain activity (EEG) or eye movement (EOG).", "EEG"),
            "fs_hz": ("How many readings the channel records per second. This can vary between channels.", "160 Hz"),
            "unit": ("The measurement unit after calibration. An empty field means the unit is unknown.", "uV (microvolts)"),
            "unit_source": ("Where the unit came from, such as the source file or the software that read it.", "file_header"),
            "unit_confidence": ("Whether the unit is verified, inferred from other evidence or unknown.", "verified"),
            "unit_reference": ("The file field, document or citation supporting the unit.", "EDF signal header (physical dimension)"),
            "gain": ("Multiply the stored number by this factor to start the conversion to physical units.", "1.0"),
            "offset": ("Add this amount after multiplying by the gain. The result is the calibrated reading.", "0.0"),
            "n_samples": ("How many readings this channel contains across the entire recording.", "20,000"),
            "details": ("Extra information specific to this channel, such as a filter used during acquisition.", "Prefilter settings"),
        },
    ),
    "electrode": (
        "An electrode is a sensor placed on the body. This table records the electrode’s "
        "name and, when available, its location. A name such as C3 can be known even "
        "when nobody supplied measured coordinates. Check the coordinate system and "
        "units before plotting locations.",
        {
            "recording_id": ("The recording in which the electrode was used.", "105"),
            "electrode_no": ("The number that identifies the electrode within this recording.", "8"),
            "name": ("The label of the electrode or sensor location.", "C3"),
            "x": ("The first position coordinate, if supplied.", "−45"),
            "y": ("The second position coordinate, if supplied.", "8"),
            "z": ("The third position coordinate. A flat map can leave this empty.", "68"),
            "coordinate_frame": ("The coordinate system that defines the origin and direction of each axis.", "Head coordinates"),
            "unit": ("The unit of distance used for the coordinates.", "mm"),
            "provenance": ("How the position was obtained. The value label_only means only a name was available.", "Measured by the provider"),
        },
    ),
    "channel_electrode": (
        "One [channel](#channel) can measure the voltage difference between two [electrodes](#electrode). This "
        "table gives each electrode a role in that measurement. In CHB-MIT, F7 is the "
        "reference for FP1-F7 and the active electrode for F7-T7. Each contribution gets "
        "its own row.",
        {
            "recording_id": ("The recording in which this connection applies.", "105"),
            "ordinal": ("The channel number within that recording. Look it up together with recording_id.", "8"),
            "electrode_no": ("The number of the contributing electrode within the same recording.", "8"),
            "role": ("What the electrode contributes to the measurement, such as the active or reference input.", "active"),
        },
    ),
    "signal_block": (
        "This is where the actual readings are stored. The loaders put up to 32,768 "
        "consecutive readings from one channel in each row. To retrieve two seconds of C3 at 160 Hz, "
        "the Python library reads the blocks covering those 320 samples and returns "
        "the requested interval.",
        {
            "recording_id": ("The recording that contains these readings.", "105"),
            "ordinal": ("The number of the channel that produced the readings.", "8"),
            "first_sample": ("The position of the first reading in this block, counting from zero. Divide by fs_hz to get seconds from the recording start.", "0"),
            "n_samples": ("The number of readings in this block alone. A long channel spans multiple blocks.", "20,000"),
            "dtype": ("The format used to reconstruct each number, including its size and byte order.", "<i4 (32-bit little-endian integer)"),
            "payload": ("The sequence of readings compressed with zlib. The library unpacks it before applying gain and offset.", "Compressed bytes"),
        },
    ),
    "annotation": (
        "An annotation marks something that happened during a [recording](#recording). "
        "It connects the time of an event to an [action](#action), if known. In the example from EEGMMI "
        "Run 04, the first right-hand imagery cue starts 4.2 seconds into the recording "
        "and lasts 4.1 seconds. You can study just the first two seconds without changing "
        "the recorded duration.",
        {
            "recording_id": ("The recording in which the event occurred.", "105"),
            "ordinal": ("The event’s position in the list, starting at zero. Events and channels have separate numbering.", "1"),
            "action_id": ("The activity or condition this event represents, when known.", "5"),
            "onset_s": ("Seconds from the beginning of the recording to the start of the event.", "4.2 s"),
            "duration_s": ("How long the event lasted in seconds. A missing duration means the length is unknown.", "4.1 s"),
            "source_code": ("The original marker supplied by the dataset.", "T2"),
            "details": ("Extra information about the event, such as which channel it concerns.", "Channel label"),
        },
    ),
    "action": (
        "This table gives an event a meaning that researchers can search for. In EEGMMI, "
        "T2 means moving the right hand in Run 03 and imagining that movement in Run 04. "
        "The loader uses both the run and the original marker to select the action. "
        "Many events can point to the same action.",
        {
            "action_id": ("The number that identifies this activity or condition.", "5"),
            "label": ("The unique name used to find matching events. MI denotes motor imagery.", "MI:right"),
            "description": ("A longer explanation of what the participant did or what the event indicates.", "Imagine moving the right hand"),
        },
    ),
    "experiment": (
        "One row describes a study that you choose to save. For example, a researcher "
        "could record how a classifier used C3, Cz and C4 to distinguish imagined left "
        "and right hand movements. The design goes here. Participant assignments go in "
        "[split_member](#split_member).",
        {
            "experiment_id": ("The number used to find this experiment and its participant assignments.", "9"),
            "name": ("A short title for the study.", "Left or right hand?"),
            "protocol": ("The procedure saved as structured data (JSON). It can include the channels, time window and evaluation method.", '{"seconds": 2}'),
            "seed": ("The starting number for a random procedure, if one was used. Keeping it helps repeat the same selection.", "42"),
        },
    ),
    "split_member": (
        "When you repeat a training and testing procedure with a different test group "
        "each time, each repetition is called a fold. One row assigns a participant to "
        "one group in one fold. This lets you keep that participant’s recordings "
        "together, so the same person’s recordings stay out of the training set when you test on that person.",
        {
            "experiment_id": ("The experiment that uses this assignment.", "9"),
            "subject_id": ("The participant assigned to the group.", "31"),
            "fold_no": ("Which repetition of the experiment this assignment belongs to.", "1"),
            "partition_code": ("The participant’s role in this fold, such as training, validation or testing.", "test"),
        },
    ),
    "use_policy": (
        "These are the documented conditions for using a recording. Several recordings "
        "can share one policy. Check the source agreement before using or sharing the "
        "data. A missing entry leaves the conditions unresolved. Administrators control "
        "who can actually read the data.",
        {
            "policy_id": ("The number that links a recording to these terms.", "2"),
            "fingerprint": ("A code used to recognize policies with the same terms so they can share one row.", "A 64-character checksum"),
            "access_tier": ("The access category. Public means the source is available without prior approval. Redistribution terms can differ.", "public"),
            "consent_scope": ("The purposes covered by the documented participant consent.", "Research use"),
            "dua": ("The data use agreement or a reference to it.", "Agreement reference"),
            "licence": ("The terms that govern reuse or distribution.", "Licence name or URL"),
            "retention": ("How long the data may be kept and what must happen afterwards.", "Delete at project end"),
            "deidentification": ("What was done to reduce the chance of identifying participants.", "Direct identifiers removed"),
            "expires_utc": ("When the permission expires, in Coordinated Universal Time (UTC), if specified.", "2028-01-01 00:00 UTC"),
        },
    ),
    "audit_log": (
        "Each entry records an operation involving one recording. For example, after a "
        "successful import you can look up which account loaded the recording and when. "
        "The standard loaders log completed imports. Tracking every read or export "
        "requires additional logging.",
        {
            "audit_id": ("The unique number for this log entry.", "201"),
            "recording_id": ("The recording affected by the operation.", "105"),
            "occurred_utc": ("When the operation happened in UTC. This is a database activity time, separate from the EEG recording time.", "2026-12-01 14:00 UTC"),
            "actor": ("The account that performed the operation.", "brain_loader"),
            "operation": ("What the account did.", "import"),
            "purpose": ("Why the operation was performed.", "ingestion"),
            "decision": ("The recorded outcome of the operation.", "completed"),
            "export_token": ("A code linking the entry to an export, if an export was logged.", "Empty for an import"),
        },
    ),
}


def database_tables():
    """Build searchable HTML from the schema and stop if an explanation is missing."""
    if TABLES.keys() != schema.tables.keys():
        raise ValueError("Update the table guide for " + str(TABLES.keys() ^ schema.tables.keys()))
    count = sum(len(t.columns) for t in schema.tables.values())
    sections = [f"""# Database tables

Each of the {len(TABLES)} tables in `brain_db` answers a different question. A **row** describes one item, such as a recording. A **field** is a column in a table. For example, all channels and events with the same `recording_id` belong to the same recording.

**Follow one cue.** In [EEGMMI](benchmarks.md#eegmmi) participant 1’s Run 04, the cue to imagine moving the right hand starts at 4.2 seconds. Find it in [annotation](#annotation), look up C3 in [channel](#channel) and read its samples from [signal_block](#signal_block). At 160 readings per second, the cue starts at sample **672** (4.2 × 160), counting from zero.

Use the [database diagram](schema.md) to see how the tables connect. The examples for the {count} fields mix real signal measurements with illustrative IDs, settings, study details and policy terms. A blank field means the information was not supplied or does not apply."""]

    for name, (intro, fields) in TABLES.items():
        columns = schema.tables[name].columns
        if fields.keys() != set(columns.keys()):
            raise ValueError(f"Update {name} descriptions for {fields.keys() ^ set(columns.keys())}")
        rows = [
            f'## {name} {{ #{name} }}\n\n{intro}\n',
            '<div class="db-fields">',
            f'<table aria-labelledby="{name}">',
            '<thead><tr><th scope="col">Field</th> <th scope="col">What it means</th> '
            '<th scope="col">Example</th></tr></thead>',
            '<tbody>',
        ]
        for column in columns:
            meaning, example = fields[column.name]
            sample = escape(example)
            if column.name == "source_url":
                sample = f'<a href="{sample}">PhysioNet release page</a>'
            rows.append(f'<tr><th scope="row"><code>{escape(column.name)}</code></th> '
                        f'<td>{escape(meaning)}</td> <td>{sample}</td></tr>')
        rows.extend(['</tbody>', '</table>', '</div>'])
        sections.append("\n".join(rows))
    return "\n\n".join(sections)
