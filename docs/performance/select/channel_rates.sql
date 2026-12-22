-- Aggregate channel metadata only. A source label can occur more than once
-- per recording or at different sampling rates across recordings.
SELECT d.acronym AS dataset, dr.version AS `release`, c.fs_hz,
       c.channel_type, c.source_label, c.mapped_label,
       COUNT(DISTINCT c.recording_id) AS recordings, COUNT(*) AS channel_instances
FROM dataset d
JOIN dataset_release dr USING (dataset_id)
JOIN recording r USING (release_id)
JOIN channel c USING (recording_id)
GROUP BY d.acronym, dr.version, c.fs_hz, c.channel_type, c.source_label, c.mapped_label
ORDER BY d.acronym, dr.version, c.fs_hz, c.channel_type, MIN(c.ordinal), c.source_label, c.mapped_label;
