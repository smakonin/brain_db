"""Canonical MariaDB schema. Relationships are shared by the writer, SQL export and ERD."""

import sqlalchemy as sa
from sqlalchemy.dialects.mysql import MEDIUMBLOB

schema = sa.MetaData()
C, S, I, F = sa.Column, sa.String, sa.Integer, sa.Double


def table(name, *args):
    return sa.Table(name, schema, *args, mysql_engine="InnoDB", mysql_charset="utf8mb4")


def pk(name):
    return C(name, I, primary_key=True)


def fk(parent, primary=False, optional=False):
    name = parent.primary_key.columns.values()[0].name
    return C(
        name, I, sa.ForeignKey(parent.c[name]), primary_key=primary, nullable=optional
    )


def required(name, kind):
    return C(name, kind, nullable=False)


dataset = table(
    "dataset",
    pk("dataset_id"),
    C("acronym", S(32), unique=True, nullable=False),
    C("title", S(255)),
    C("citation_doi", S(255)),
)
release = table(
    "dataset_release",
    pk("release_id"),
    fk(dataset),
    required("version", S(64)),
    C("source_url", sa.Text),
    sa.UniqueConstraint("dataset_id", "version"),
)
policy = table(
    "use_policy",
    pk("policy_id"),
    C("fingerprint", S(64), unique=True, nullable=False),
    required("access_tier", S(32)),
    C("consent_scope", sa.Text),
    C("dua", sa.Text),
    C("licence", sa.Text),
    C("retention", sa.Text),
    C("deidentification", sa.Text),
    C("expires_utc", sa.DateTime),
)
subject = table(
    "subject",
    pk("subject_id"),
    C("subject_token", S(64), unique=True, nullable=False),
    C("sex_code", S(32)),
    C("gender_code", S(32)),
)
recording = table(
    "recording",
    pk("recording_id"),
    fk(release),
    fk(subject),
    fk(policy),
    C("identity_key", S(64), nullable=False, unique=True),
    required("source_sha256", S(64)),
    required("origin", S(16)),
    C("session_code", S(64)),
    C("run_code", S(64)),
    required("part", S(96)),
    C("partition_code", S(32)),
    C("age_band", S(32)),
    C("reference", sa.Text),
    C("filters", sa.Text),
    C("line_hz", F),
    C("details", sa.JSON),
    required("reader_version", S(16)),
)
UNIT_CHECK = (
    "unit_confidence IN ('verified','inferred','unknown') AND "
    "length(trim(unit_source)) > 0 AND "
    "(unit_confidence = 'unknown' OR (unit IS NOT NULL AND length(trim(unit)) > 0 "
    "AND unit_source <> 'unknown'))"
)
channel = table(
    "channel",
    fk(recording, True),
    pk("ordinal"),
    required("source_label", S(255)),
    required("mapped_label", S(255)),
    required("channel_type", S(32)),
    required("fs_hz", F),
    C("unit", S(64)),
    C("unit_source", S(32), nullable=False, server_default="unknown"),
    C("unit_confidence", S(16), nullable=False, server_default="unknown"),
    C("unit_reference", sa.Text),
    required("gain", F),
    C("offset", F, nullable=False, quote=True),
    C("n_samples", sa.BigInteger),
    C("details", sa.JSON),
    sa.CheckConstraint("fs_hz > 0 AND ordinal >= 0"),
    sa.CheckConstraint(UNIT_CHECK, name="ck_channel_unit"),
)
electrode = table(
    "electrode",
    fk(recording, True),
    pk("electrode_no"),
    required("name", S(128)),
    C("x", F),
    C("y", F),
    C("z", F),
    C("coordinate_frame", S(64)),
    C("unit", S(32)),
    C("provenance", S(64)),
)


def channel_key():
    return sa.ForeignKeyConstraint(
        ["recording_id", "ordinal"], [channel.c.recording_id, channel.c.ordinal]
    )


link = table(
    "channel_electrode",
    pk("recording_id"),
    pk("ordinal"),
    pk("electrode_no"),
    C("role", S(32), primary_key=True),
    channel_key(),
    sa.ForeignKeyConstraint(
        ["recording_id", "electrode_no"],
        [electrode.c.recording_id, electrode.c.electrode_no],
    ),
)
block = table(
    "signal_block",
    pk("recording_id"),
    pk("ordinal"),
    C("first_sample", sa.BigInteger, primary_key=True, autoincrement=False),
    required("n_samples", I),
    required("dtype", S(16)),
    required(
        "payload", sa.LargeBinary().with_variant(MEDIUMBLOB(), "mysql", "mariadb")
    ),
    channel_key(),
    sa.CheckConstraint("first_sample >= 0 AND n_samples > 0"),
)
action = table(
    "action",
    pk("action_id"),
    C("label", S(255), nullable=False, unique=True),
    C("description", sa.Text),
)
event = table(
    "annotation",
    fk(recording, True),
    pk("ordinal"),
    fk(action, optional=True),
    required("onset_s", F),
    C("duration_s", F),
    required("source_code", S(255)),
    C("details", sa.JSON),
    sa.CheckConstraint("onset_s >= 0 AND (duration_s IS NULL OR duration_s >= 0)"),
)
experiment = table(
    "experiment",
    pk("experiment_id"),
    required("name", S(128)),
    required("protocol", sa.JSON),
    C("seed", sa.BigInteger),
)
split = table(
    "split_member",
    fk(experiment, True),
    fk(subject, True),
    pk("fold_no"),
    required("partition_code", S(32)),
)
audit = table(
    "audit_log",
    C("audit_id", sa.BigInteger().with_variant(I, "sqlite"), primary_key=True),
    fk(recording),
    required("occurred_utc", sa.DateTime),
    required("actor", S(128)),
    required("operation", S(32)),
    required("purpose", S(128)),
    required("decision", S(32)),
    C("export_token", S(64)),
)
