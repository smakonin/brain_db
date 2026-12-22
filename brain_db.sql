CREATE TABLE dataset (
	dataset_id INTEGER NOT NULL AUTO_INCREMENT,
	acronym VARCHAR(32) NOT NULL,
	title VARCHAR(255),
	citation_doi VARCHAR(255),
	PRIMARY KEY (dataset_id),
	UNIQUE (acronym)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE use_policy (
	policy_id INTEGER NOT NULL AUTO_INCREMENT,
	fingerprint VARCHAR(64) NOT NULL,
	access_tier VARCHAR(32) NOT NULL,
	consent_scope TEXT,
	dua TEXT,
	licence TEXT,
	retention TEXT,
	deidentification TEXT,
	expires_utc DATETIME,
	PRIMARY KEY (policy_id),
	UNIQUE (fingerprint)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE subject (
	subject_id INTEGER NOT NULL AUTO_INCREMENT,
	subject_token VARCHAR(64) NOT NULL,
	sex_code VARCHAR(32),
	gender_code VARCHAR(32),
	PRIMARY KEY (subject_id),
	UNIQUE (subject_token)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE action (
	action_id INTEGER NOT NULL AUTO_INCREMENT,
	label VARCHAR(255) NOT NULL,
	description TEXT,
	PRIMARY KEY (action_id),
	UNIQUE (label)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE experiment (
	experiment_id INTEGER NOT NULL AUTO_INCREMENT,
	name VARCHAR(128) NOT NULL,
	protocol JSON NOT NULL,
	seed BIGINT,
	PRIMARY KEY (experiment_id)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE dataset_release (
	release_id INTEGER NOT NULL AUTO_INCREMENT,
	dataset_id INTEGER NOT NULL,
	version VARCHAR(64) NOT NULL,
	source_url TEXT,
	PRIMARY KEY (release_id),
	UNIQUE (dataset_id, version),
	FOREIGN KEY(dataset_id) REFERENCES dataset (dataset_id)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE split_member (
	experiment_id INTEGER NOT NULL,
	subject_id INTEGER NOT NULL,
	fold_no INTEGER NOT NULL,
	partition_code VARCHAR(32) NOT NULL,
	PRIMARY KEY (experiment_id, subject_id, fold_no),
	FOREIGN KEY(experiment_id) REFERENCES experiment (experiment_id),
	FOREIGN KEY(subject_id) REFERENCES subject (subject_id)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE recording (
	recording_id INTEGER NOT NULL AUTO_INCREMENT,
	release_id INTEGER NOT NULL,
	subject_id INTEGER NOT NULL,
	policy_id INTEGER NOT NULL,
	identity_key VARCHAR(64) NOT NULL,
	source_sha256 VARCHAR(64) NOT NULL,
	origin VARCHAR(16) NOT NULL,
	session_code VARCHAR(64),
	run_code VARCHAR(64),
	part VARCHAR(96) NOT NULL,
	partition_code VARCHAR(32),
	age_band VARCHAR(32),
	reference TEXT,
	filters TEXT,
	line_hz DOUBLE,
	details JSON,
	reader_version VARCHAR(16) NOT NULL,
	PRIMARY KEY (recording_id),
	FOREIGN KEY(release_id) REFERENCES dataset_release (release_id),
	FOREIGN KEY(subject_id) REFERENCES subject (subject_id),
	FOREIGN KEY(policy_id) REFERENCES use_policy (policy_id),
	UNIQUE (identity_key)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE channel (
	recording_id INTEGER NOT NULL,
	ordinal INTEGER NOT NULL,
	source_label VARCHAR(255) NOT NULL,
	mapped_label VARCHAR(255) NOT NULL,
	channel_type VARCHAR(32) NOT NULL,
	fs_hz DOUBLE NOT NULL,
	unit VARCHAR(64),
	unit_source VARCHAR(32) NOT NULL DEFAULT 'unknown',
	unit_confidence VARCHAR(16) NOT NULL DEFAULT 'unknown',
	unit_reference TEXT,
	gain DOUBLE NOT NULL,
	`offset` DOUBLE NOT NULL,
	n_samples BIGINT,
	details JSON,
	PRIMARY KEY (recording_id, ordinal),
	CHECK (fs_hz > 0 AND ordinal >= 0),
	CONSTRAINT ck_channel_unit CHECK (unit_confidence IN ('verified','inferred','unknown') AND length(trim(unit_source)) > 0 AND (unit_confidence = 'unknown' OR (unit IS NOT NULL AND length(trim(unit)) > 0 AND unit_source <> 'unknown'))),
	FOREIGN KEY(recording_id) REFERENCES recording (recording_id)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE electrode (
	recording_id INTEGER NOT NULL,
	electrode_no INTEGER NOT NULL,
	name VARCHAR(128) NOT NULL,
	x DOUBLE,
	y DOUBLE,
	z DOUBLE,
	coordinate_frame VARCHAR(64),
	unit VARCHAR(32),
	provenance VARCHAR(64),
	PRIMARY KEY (recording_id, electrode_no),
	FOREIGN KEY(recording_id) REFERENCES recording (recording_id)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE annotation (
	recording_id INTEGER NOT NULL,
	ordinal INTEGER NOT NULL,
	action_id INTEGER,
	onset_s DOUBLE NOT NULL,
	duration_s DOUBLE,
	source_code VARCHAR(255) NOT NULL,
	details JSON,
	PRIMARY KEY (recording_id, ordinal),
	CHECK (onset_s >= 0 AND (duration_s IS NULL OR duration_s >= 0)),
	FOREIGN KEY(recording_id) REFERENCES recording (recording_id),
	FOREIGN KEY(action_id) REFERENCES action (action_id)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE audit_log (
	audit_id BIGINT NOT NULL AUTO_INCREMENT,
	recording_id INTEGER NOT NULL,
	occurred_utc DATETIME NOT NULL,
	actor VARCHAR(128) NOT NULL,
	operation VARCHAR(32) NOT NULL,
	purpose VARCHAR(128) NOT NULL,
	decision VARCHAR(32) NOT NULL,
	export_token VARCHAR(64),
	PRIMARY KEY (audit_id),
	FOREIGN KEY(recording_id) REFERENCES recording (recording_id)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE channel_electrode (
	recording_id INTEGER NOT NULL,
	ordinal INTEGER NOT NULL,
	electrode_no INTEGER NOT NULL,
	`role` VARCHAR(32) NOT NULL,
	PRIMARY KEY (recording_id, ordinal, electrode_no, `role`),
	FOREIGN KEY(recording_id, ordinal) REFERENCES channel (recording_id, ordinal),
	FOREIGN KEY(recording_id, electrode_no) REFERENCES electrode (recording_id, electrode_no)
)ENGINE=InnoDB CHARSET=utf8mb4;
CREATE TABLE signal_block (
	recording_id INTEGER NOT NULL,
	ordinal INTEGER NOT NULL,
	first_sample BIGINT NOT NULL,
	n_samples INTEGER NOT NULL,
	dtype VARCHAR(16) NOT NULL,
	payload MEDIUMBLOB NOT NULL,
	PRIMARY KEY (recording_id, ordinal, first_sample),
	FOREIGN KEY(recording_id, ordinal) REFERENCES channel (recording_id, ordinal),
	CHECK (first_sample >= 0 AND n_samples > 0)
)ENGINE=InnoDB CHARSET=utf8mb4;
